"""Deterministic single-writer, price-time priority exchange with pretrade reservations.

Call from one event-loop thread only. External transports must serialize commands.
All monetary amounts are integer ticks * lots; fees are ticks per executed lot.
"""
from collections import deque
from dataclasses import dataclass, field
import heapq
from .models import BUY, SELL, OrderRequest, Order, Fill, RiskConfig, AccountView

@dataclass(slots=True)
class Account:
    cash: int
    initial_cash: int
    inventory: int = 0
    fees: int = 0
    bought: int = 0
    sold: int = 0
    peak: int = 0
    max_drawdown: int = 0
    halted: bool = False
    risk: RiskConfig | None = None
    open_ids: set = field(default_factory=set)

    def equity(self, mid):
        return self.cash + self.inventory * mid

class Exchange:
    def __init__(self):
        self.accounts = {}
        self.orders = {}
        self.requests = {}   # includes rejected/cancelled orders for idempotency
        self.results = {}
        self.levels = {BUY: {}, SELL: {}}
        self.heaps = {BUY: [], SELL: []}
        self.fills = []
        self.fee_pool = 0
        self.step = 0
        self.rejections = {}
        self.cancelled = 0

    def register(self, owner, risk=None, cash=0):
        if owner in self.accounts:
            raise ValueError('duplicate owner')
        initial = risk.initial_cash if risk else cash
        self.accounts[owner] = Account(initial, initial, peak=initial, risk=risk)

    def _best(self, side):
        h, levels = self.heaps[side], self.levels[side]
        while h:
            p = -h[0] if side == BUY else h[0]
            q = levels.get(p)
            if q:
                while q and q[0] not in self.orders:
                    q.popleft()
                if q:
                    return p
                del levels[p]
            heapq.heappop(h)
        return None

    def best(self, side):
        p = self._best(side)
        return p, sum(self.orders[i].remaining for i in self.levels[side].get(p, ()) if i in self.orders)

    def _remove(self, oid):
        o = self.orders.pop(oid, None)
        if o:
            self.accounts[o.request.owner].open_ids.discard(oid)
            # eager cleanup of empty price levels via best; lazy queue deletion
        return o

    def cancel(self, owner, oid):
        o = self.orders.get(oid)
        if not o or o.request.owner != owner:
            return False
        self._remove(oid)
        self.cancelled += 1
        return True

    def cancel_all(self, owner):
        for oid in sorted(self.accounts[owner].open_ids):
            self.cancel(owner, oid)
        # Remove stale heap/queue entries, including non-top levels, so cancels do not leak memory.
        for side in (BUY, SELL):
            levels = self.levels[side]
            for p in list(levels):
                q = deque(i for i in levels[p] if i in self.orders)
                if q:
                    levels[p] = q
                else:
                    del levels[p]
            self.heaps[side] = [(-p if side == BUY else p) for p in levels]
            heapq.heapify(self.heaps[side])

    def _reject(self, r, reason):
        self.results[r.order_id] = reason
        self.rejections[reason] = self.rejections.get(reason, 0) + 1
        return reason

    def _risk_reason(self, r):
        a = self.accounts[r.owner]
        cfg = a.risk
        if cfg is None:
            return None
        if r.reduce_only:
            if r.post_only or not a.halted or a.open_ids or r.side * a.inventory >= 0 or r.qty > abs(a.inventory):
                return 'invalid_reduction'
            if r.qty > cfg.order_limit:
                return 'order_limit'
            return None  # risk-reducing emergency cover may consume cash after a gap
        if a.halted:
            return 'halted'
        if r.qty > cfg.order_limit:
            return 'order_limit'
        buys = sells = buy_notional = sell_notional = 0
        for oid in a.open_ids:
            o = self.orders[oid]
            if o.request.side == BUY:
                buys += o.remaining
                buy_notional += o.remaining * o.request.price
            else:
                sells += o.remaining
                sell_notional += o.remaining * o.request.price
        if r.side == BUY:
            buys += r.qty
            buy_notional += r.price * r.qty
        else:
            sells += r.qty
            sell_notional += r.price * r.qty
        if a.inventory + buys > cfg.position_limit or a.inventory - sells < -cfg.position_limit:
            return 'position_limit'
        # Conservative submission-time notional: current inventory at new limit price plus all working orders.
        if abs(a.inventory) * r.price + buy_notional + sell_notional > cfg.max_notional:
            return 'notional_limit'
        # Long-side cash reservation incl. fees. Shorting permitted within position limit.
        if r.side == BUY and buy_notional + buys * cfg.fee_per_lot > a.cash:
            return 'cash_limit'
        return None

    def submit(self, r: OrderRequest):
        if not isinstance(r.order_id, str) or not r.order_id:
            return 'invalid_id'
        if r.order_id in self.requests:
            return self.results[r.order_id] if self.requests[r.order_id] == r else 'duplicate_conflict'
        self.requests[r.order_id] = r
        if (not isinstance(r.owner, str) or r.owner not in self.accounts or type(r.side) is not int
            or r.side not in (BUY, SELL) or type(r.price) is not int or type(r.qty) is not int
            or r.price <= 0 or r.qty <= 0 or type(r.post_only) is not bool or type(r.reduce_only) is not bool):
            return self._reject(r, 'invalid_order')
        reason = self._risk_reason(r)
        if reason:
            return self._reject(r, reason)
        opposite = -r.side
        best = self._best(opposite)
        crosses = best is not None and (r.price >= best if r.side == BUY else r.price <= best)
        if crosses and r.post_only:
            return self._reject(r, 'post_only_cross')
        remaining = r.qty
        # Non-post-only orders are immediate-or-cancel; never rest their residual.
        if not r.post_only:
            while remaining:
                p = self._best(opposite)
                if p is None or (r.price < p if r.side == BUY else r.price > p):
                    break
                oid = self.levels[opposite][p][0]
                maker = self.orders[oid]
                if maker.request.owner == r.owner:
                    # Cancel taker residual, never self trade or bypass FIFO.
                    break
                qty = min(remaining, maker.remaining)
                self._execute(maker, r, qty)
                remaining -= qty
                maker.remaining -= qty
                if not maker.remaining:
                    self._remove(oid)
            self.results[r.order_id] = 'filled' if not remaining else ('partial_ioc' if remaining < r.qty else 'unfilled_ioc')
        else:
            self.orders[r.order_id] = Order(r, remaining)
            self.accounts[r.owner].open_ids.add(r.order_id)
            levels = self.levels[r.side]
            if r.price not in levels:
                levels[r.price] = deque()
                heapq.heappush(self.heaps[r.side], -r.price if r.side == BUY else r.price)
            levels[r.price].append(r.order_id)
            self.results[r.order_id] = 'resting'
        return self.results[r.order_id]

    def _execute(self, maker, taker, qty):
        p = maker.request.price
        for owner, side in ((maker.request.owner, -taker.side), (taker.owner, taker.side)):
            a = self.accounts[owner]
            fee = qty * (a.risk.fee_per_lot if a.risk else 0)
            a.cash -= side * p * qty + fee
            a.inventory += side * qty
            a.fees += fee
            self.fee_pool += fee
            if side == BUY:
                a.bought += qty
            else:
                a.sold += qty
            if a.risk and abs(a.inventory) > a.risk.position_limit:
                raise AssertionError('position invariant breached')
        self.fills.append(Fill(len(self.fills)+1, maker.request.owner, taker.owner,
                               maker.request.order_id, taker.order_id, taker.side, p, qty, self.step))

    def mark(self, mid):
        for owner, a in self.accounts.items():
            eq = a.equity(mid)
            a.peak = max(a.peak, eq)
            a.max_drawdown = max(a.max_drawdown, a.peak - eq)
            if a.risk and not a.halted and a.peak - eq >= a.risk.max_drawdown:
                a.halted = True
                self.cancel_all(owner)

    def account_view(self, owner, mid):
        a = self.accounts[owner]
        return AccountView(a.inventory, a.equity(mid), a.risk.position_limit, a.halted)

    def assert_invariants(self):
        assert sum(a.inventory for a in self.accounts.values()) == 0
        assert sum(a.cash for a in self.accounts.values()) + self.fee_pool == sum(a.initial_cash for a in self.accounts.values())
        bid, _ = self.best(BUY); ask, _ = self.best(SELL)
        assert bid is None or ask is None or bid < ask
        for owner, a in self.accounts.items():
            assert all(self.orders[i].request.owner == owner for i in a.open_ids)
            if a.risk:
                b = sum(self.orders[i].remaining for i in a.open_ids if self.orders[i].request.side == BUY)
                s = sum(self.orders[i].remaining for i in a.open_ids if self.orders[i].request.side == SELL)
                assert a.inventory + b <= a.risk.position_limit
                assert a.inventory - s >= -a.risk.position_limit
                assert not a.halted or not a.open_ids
        assert all(0 < o.remaining <= o.request.qty and i in self.accounts[o.request.owner].open_ids for i,o in self.orders.items())
