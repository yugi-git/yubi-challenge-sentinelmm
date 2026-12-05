"""Transport-neutral boundary. No assumption about the official Yubi protocol."""
from typing import Protocol
from .models import MarketView, AccountView, Quote
from .strategies import Maker

class QuotePolicy(Protocol):
    def quotes(self, market: MarketView, account: AccountView) -> list[Quote]: ...

class TournamentAdapter:
    """Translate validated public snapshots to intents; gateway owns execution and reservations.

    One instance per instrument/session. Call once per increasing event sequence.
    The official wire protocol and authentication must be implemented when published.
    """
    def __init__(self, policy: QuotePolicy | None = None):
        self.policy=policy or Maker()
        self.last_step=-1
        self.last_quotes=()
        self.last_input=None

    def on_snapshot(self, market: MarketView, account: AccountView) -> tuple[Quote,...]:
        if market.step < self.last_step: raise ValueError('out-of-order snapshot')
        if market.step == self.last_step:
            if (market,account)!=self.last_input: raise ValueError('conflicting snapshot')
            return self.last_quotes
        if market.mid<=0 or market.bid<=0 or market.ask<=market.bid or account.limit<=0 or abs(account.inventory)>account.limit or market.bid_depth<0 or market.ask_depth<0 or market.remaining_steps<0:
            raise ValueError('invalid snapshot')
        quotes=tuple(self.policy.quotes(market,account))
        self.last_step=market.step; self.last_input=(market,account); self.last_quotes=quotes
        return quotes
