"""Integer tick/lot domain objects. No floating point in the exchange ledger."""
from dataclasses import dataclass

BUY, SELL = 1, -1

@dataclass(frozen=True, slots=True)
class OrderRequest:
    order_id: str
    owner: str
    side: int
    price: int
    qty: int
    post_only: bool = True
    reduce_only: bool = False

@dataclass(slots=True)
class Order:
    request: OrderRequest
    remaining: int

@dataclass(frozen=True, slots=True)
class Fill:
    fill_id: int
    maker: str
    taker: str
    maker_order: str
    taker_order: str
    taker_side: int
    price: int
    qty: int
    step: int

@dataclass(frozen=True, slots=True)
class Quote:
    side: int
    price: int
    qty: int

@dataclass(frozen=True, slots=True)
class MarketView:
    step: int
    mid: int
    bid: int
    ask: int
    bid_depth: int
    ask_depth: int
    last_flow: int
    remaining_steps: int

@dataclass(frozen=True, slots=True)
class AccountView:
    inventory: int
    equity: int
    limit: int
    halted: bool

@dataclass(frozen=True, slots=True)
class RiskConfig:
    position_limit: int = 60
    order_limit: int = 12
    max_drawdown: int = 2500
    initial_cash: int = 1000000
    fee_per_lot: int = 1
    max_notional: int = 1500000

    def __post_init__(self):
        for k in ('position_limit','order_limit','max_drawdown','initial_cash','max_notional'):
            if type(getattr(self,k)) is not int or getattr(self,k) <= 0:
                raise ValueError(f'{k} must be a positive integer')
        if type(self.fee_per_lot) is not int or self.fee_per_lot < 0:
            raise ValueError('fee_per_lot must be a nonnegative integer')
