"""Pure quoting policies consume only observable market/account snapshots."""
from math import ceil, floor, sqrt, log1p
from .models import BUY, SELL, Quote

class Features:
    def __init__(self, alpha=.12):
        self.alpha = alpha
        self.prev = None
        self.var = 4.0
        self.drift = self.flow = 0.0
        self.vol = 2.0
        self.imbalance = 0.0

    def update(self, v):
        a = self.alpha
        if self.prev is not None:
            d = v.mid-self.prev
            self.var = (1-a)*self.var+a*d*d
            self.drift = (1-a)*self.drift+a*d
        self.prev = v.mid
        self.vol = sqrt(max(.25,self.var))
        self.flow = (1-a)*self.flow+a*max(-1,min(1,v.last_flow/12))
        self.imbalance = (v.bid_depth-v.ask_depth)/max(1,v.bid_depth+v.ask_depth)

    @property
    def pressure(self):
        return max(-1.,min(1., .50*self.flow+.30*self.drift/max(1,self.vol)+.20*self.imbalance))

    @property
    def toxicity(self):
        # Heuristic score, not a calibrated probability.
        return min(1., .55*abs(self.pressure)+.30*min(1.,abs(self.drift)/max(1,self.vol))+.15*min(1.,self.vol/10))

class Maker:
    def __init__(self, mode='sentinel', size=8, half_spread=3, gamma=.012, kappa=.35):
        self.mode, self.size, self.half_spread = mode,size,half_spread
        self.gamma,self.kappa = gamma,kappa
        self.f = Features()
        self.last_toxicity=0.

    def quotes(self, v, a):
        self.f.update(v)
        self.last_toxicity = self.f.toxicity
        if a.halted: return []
        q = a.inventory
        ratio = q/a.limit
        horizon = min(1.,v.remaining_steps/80)
        vol = self.f.vol
        # Bounded normalized horizon approximation to finite-horizon reservation pricing.
        center = v.mid
        half = self.half_spread
        buy_extra = sell_extra = 0.
        size = self.size
        if self.mode in ('as','sentinel'):
            center -= self.gamma*q*vol**2*horizon
            half = max(1., self.gamma*vol**2*horizon/2 + (1/self.gamma)*log1p(self.gamma/self.kappa))
        if self.mode == 'sentinel':
            pressure, toxicity = self.f.pressure,self.f.toxicity
            center += 2.5*pressure*vol
            center -= 5*ratio
            half += 0.5*vol+4*toxicity
            # Buys are exposed to falling prices, sells to rising prices.
            buy_extra = max(0.,-pressure)*vol*2.5
            sell_extra = max(0.,pressure)*vol*2.5
            size = max(1,int(self.size*(1-.65*toxicity)))
        elif self.mode == 'aggressive':
            half = 1.
            size = self.size
        # Rest strictly outside opposite best; integer ticks, no self-cross.
        bid = min(v.ask-1, floor(center-half-buy_extra))
        ask = max(v.bid+1, ceil(center+half+sell_extra),bid+1)
        if self.mode == 'sentinel' and v.remaining_steps < 30:
            # Near horizon, prioritize closing inventory using passive orders.
            if q>0: ask=max(v.bid+1,min(ask,v.mid+1))
            if q<0: bid=min(v.ask-1,max(bid,v.mid-1))
        bsize = min(size,a.limit-q)
        ssize = min(size,a.limit+q)
        if self.mode == 'sentinel':
            bsize = min(bsize,max(0,ceil(size*(1-max(0,ratio)))))
            ssize = min(ssize,max(0,ceil(size*(1-max(0,-ratio)))))
            if self.f.toxicity>.72:
                if self.f.pressure<0: bsize=0
                else: ssize=0
            if v.remaining_steps<30:
                if q>=0: bsize=0
                if q<=0: ssize=0
                bsize=min(bsize,max(0,-q)); ssize=min(ssize,max(0,q))
        return ([Quote(BUY,bid,bsize)] if bid>0 and bsize>0 else []) + ([Quote(SELL,ask,ssize)] if ask>0 and ssize>0 else [])
