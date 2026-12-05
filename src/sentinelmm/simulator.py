"""Seeded market tapes, shared matching arena and causal strategy evaluation."""
from dataclasses import dataclass
from random import Random
from time import perf_counter_ns
from statistics import mean, pstdev
from math import sqrt, ceil
from .models import BUY, SELL, OrderRequest, MarketView, RiskConfig
from .exchange import Exchange
from .strategies import Maker

SCENARIOS=('normal','trend','toxic','crash','illiquid','volatile','mixed')
MODES=('sentinel','fixed','as','aggressive')

@dataclass(frozen=True,slots=True)
class Tick:
    mid:int
    depth_bid:int
    depth_ask:int
    side:int
    size:int
    actor:str
    sweep:int


def generate_tape(seed, steps, scenario):
    if scenario not in SCENARIOS or steps<2: raise ValueError('invalid scenario or steps')
    rng=Random(seed)
    mids=[10000]
    regimes=[]
    for i in range(steps):
        regime=scenario if scenario!='mixed' else ('normal','trend','toxic','volatile','illiquid','crash')[min(5,i*6//steps)]
        regimes.append(regime)
        drift={'trend':1.7,'toxic':0.6,'crash':0}.get(regime,0)
        sd={'volatile':9,'toxic':4,'illiquid':3,'crash':3}.get(regime,1.4)
        shock=-90 if regime=='crash' and (i==steps//2 or (scenario=='mixed' and i==steps*11//12)) else 0
        mids.append(max(100,mids[-1]+round(rng.gauss(drift,sd))+shock))
    tape=[]
    for i,regime in enumerate(regimes):
        mid=mids[i]
        # Informed background adversary receives private future shock; never exposed to makers.
        informed=rng.random()<({'toxic':.72,'crash':.45,'trend':.25,'mixed':.2}.get(regime,.09))
        if informed:
            delta=mids[min(steps,i+3)]-mid
            side=BUY if delta>0 else SELL if delta<0 else rng.choice((BUY,SELL))
            actor='informed'; size=rng.randint(9,24); sweep=12
        elif rng.random()<.25:
            side=BUY if i and mid>mids[i-1] else SELL if i and mid<mids[i-1] else rng.choice((BUY,SELL))
            actor='momentum'; size=rng.randint(3,12); sweep=8
        else:
            side=rng.choice((BUY,SELL)); actor='noise'; size=rng.randint(2,16); sweep=7
        low,high=(3,9) if regime=='illiquid' else (20,55)
        tape.append(Tick(mid,rng.randint(low,high),rng.randint(low,high),side,size,actor,sweep))
    return tape


def percentile(values,p):
    return sorted(values)[max(0,ceil(p*len(values))-1)] if values else 0


def simulate(tape, modes, risk=None, *, trace=False, callback=None, check=True):
    if not modes or len(set(modes))!=len(modes) or any(m not in MODES for m in modes): raise ValueError('invalid maker modes')
    risk=risk or RiskConfig()
    x=Exchange()
    agents={m:Maker(m,size=min(8,risk.order_limit)) for m in modes}
    for m in modes: x.register(m,risk)
    for m in ('background','noise','momentum','informed'): x.register(m)
    equity={m:[risk.initial_cash] for m in modes}
    pnl_history=[]; lat=[]; strategy_lat={m:[] for m in modes}; posted={m:0 for m in modes}
    # actual signed executed flow, not unfilled attempts
    prev_flow=0
    def unwind(i, mid, phase):
        for m in modes:
            a=x.accounts[m]
            if a.halted and a.inventory:
                side=SELL if a.inventory>0 else BUY
                qty=min(abs(a.inventory),risk.order_limit)
                # Marketable bounded IOC; retry in subsequent phases if liquidity is insufficient.
                x.submit(OrderRequest(f"unwind:{i}:{phase}:{m}",m,side,max(1,mid+side*25),qty,False,True))
    start=perf_counter_ns()
    for i,t in enumerate(tape):
        ts=perf_counter_ns(); x.step=i; first_fill=len(x.fills)
        # Observe current public reference price, then refresh background quotes.
        x.mark(t.mid)
        x.cancel_all('background')
        # Remove stale quotes before public snapshot; shared competition uses rotating order priority.
        for m in modes: x.cancel_all(m)
        for side,depth in ((BUY,t.depth_bid),(SELL,t.depth_ask)):
            for level in range(2):
                p=t.mid-side*(6+level*5)
                x.submit(OrderRequest(f'bg:{i}:{side}:{level}','background',side,p,depth))
        unwind(i,t.mid,"pre")
        bp,bd=x.best(BUY); ap,ad=x.best(SELL)
        # Empty book side: fall back to reference boundary with zero depth.
        bp=bp if bp is not None else max(1,t.mid-6)
        ap=ap if ap is not None else t.mid+6
        view=MarketView(i,t.mid,bp,ap,bd,ad,prev_flow,len(tape)-i)
        ordered=list(modes[i%len(modes):])+list(modes[:i%len(modes)])
        proposals={}
        for m in ordered:
            st=perf_counter_ns()
            proposals[m]=agents[m].quotes(view,x.account_view(m,t.mid))
            strategy_lat[m].append(perf_counter_ns()-st)
        for m in ordered:
            for j,q in enumerate(proposals[m]):
                r=x.submit(OrderRequest(f'{m}:{i}:{j}',m,q.side,q.price,q.qty))
                if r=='resting': posted[m]+=q.qty
        before=len(x.fills)
        x.submit(OrderRequest(f'flow:{i}',t.actor,t.side,max(1,t.mid+t.side*t.sweep),t.size,False))
        prev_flow=t.side*sum(f.qty for f in x.fills[before:])
        x.mark(t.mid)
        unwind(i,t.mid,"post")
        x.mark(t.mid)
        if check: x.assert_invariants()
        for m in modes: equity[m].append(x.accounts[m].equity(t.mid))
        lat.append(perf_counter_ns()-ts)
        if trace or callback:
            row={'step':i+1,'mid':t.mid,'agents':{m:{'pnl':equity[m][-1]-risk.initial_cash,'inventory':x.accounts[m].inventory,'halted':x.accounts[m].halted,'toxicity':round(agents[m].last_toxicity,4)} for m in modes}}
            # Read-only display telemetry; never used by quoting or risk decisions.
            book={}
            for side,label in ((BUY,'bids'),(SELL,'asks')):
                levels={}
                for order in x.orders.values():
                    if order.request.side==side:
                        price=order.request.price
                        levels[price]=levels.get(price,0)+order.remaining
                book[label]=[[p,levels[p]] for p in sorted(levels,reverse=side==BUY)[:8]]
            row.update(book=book, flow=prev_flow, fills=[{'id':f.fill_id,'price':f.price,'qty':f.qty,'side':f.taker_side,'maker':f.maker,'taker':f.taker} for f in x.fills[first_fill:]],
                       position_limit=risk.position_limit, drawdown_trigger=risk.max_drawdown,
                       checked=check, total_fills=len(x.fills))
            for m in modes:
                a=x.accounts[m]
                row['agents'][m].update(drawdown=a.max_drawdown, fees=a.fees, filled=a.bought+a.sold)
            if trace: pnl_history.append(row)
            if callback: callback(row)
    elapsed=perf_counter_ns()-start
    final_mid=tape[-1].mid
    markouts={m:[] for m in modes}
    for f in x.fills:
        if f.maker in markouts and f.step+3<len(tape):
            markouts[f.maker].append((-f.taker_side*(tape[f.step+3].mid-f.price),f.qty))
    metrics={}
    for m in modes:
        a=x.accounts[m]; e=equity[m]
        # mark-to-market, not fictitious liquidation at mid; costs already booked.
        changes=[(b-a)/risk.initial_cash for a,b in zip(e,e[1:])]
        sd=pstdev(changes) if len(changes)>1 else 0
        mo=markouts[m]; total=a.bought+a.sold
        metrics[m]={'pnl':a.equity(final_mid)-risk.initial_cash,'cash':a.cash,'inventory':a.inventory,
                    'fees':a.fees,'max_drawdown':a.max_drawdown,'halted':a.halted,'filled_lots':total,
                    'posted_lots':posted[m],'fill_rate':round(sum(f.qty for f in x.fills if f.maker==m)/max(1,posted[m]),6),
                    'sharpe_per_step':round(mean(changes)/sd,6) if sd else None,
                    'markout_3_ticks':round(sum(p*q for p,q in mo)/sum(q for _,q in mo),6) if mo else None,
                    'strategy_p50_us':round(percentile(strategy_lat[m],.50)/1000,3),
                    'strategy_p95_us':round(percentile(strategy_lat[m],.95)/1000,3),
                    'strategy_p99_us':round(percentile(strategy_lat[m],.99)/1000,3)}
    x.assert_invariants()
    return {'metrics':metrics,'steps':len(tape),'fills':len(x.fills),'rejections':x.rejections,'invariant_violations':0 if check else None,
            'elapsed_seconds':round(elapsed/1e9,6),'steps_per_second':round(len(tape)*1e9/max(1,elapsed),2),
            'event_p50_us':round(percentile(lat,.5)/1000,3),'event_p95_us':round(percentile(lat,.95)/1000,3),'event_p99_us':round(percentile(lat,.99)/1000,3),
            'history':pnl_history}
