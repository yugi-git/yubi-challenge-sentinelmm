# Technical defense rehearsal

- **Why market making?** Earn bid–ask spread from liquidity provision, offset by adverse markouts, inventory revaluation, and fees. P&L includes inventory marked at the final reference; it is not all realized cash.
- **Why A-S-inspired?** Reservation price moves against inventory; volatility and remaining horizon increase inventory risk. The model's arrival intensity and risk-aversion parameters are not calibrated to real markets. Here discrete event approximation and additional pressure make it adaptive.
- **How is toxicity estimated?** EWMA flow, drift and displayed imbalance produce signed pressure; bounded magnitude/volatility yields a heuristic toxicity score. It does not use future prices. The synthetic informed adversary sees a three-step future price change; only offline markout evaluation uses future prices for makers.
- **Why separate risk from policy?** Strategy bugs cannot bypass exchange reservation and order validation. Reserving both same-side pending quantities and inventory avoids overshoot after multiple partial fills.
- **How do you prevent double execution?** Immutable request ID lookup; identical retry returns prior acceptance status without rematching. Conflicting payload rejected. FIFO resting orders are reduced once and removed on completion. In production persist IDs and acknowledgements durably before sending responses.
- **What happens when the market gaps?** Mark equity, latch drawdown halt, cancel outstanding quotes and permit bounded reduce-only IOC. The unwind can be partial or fail; retry later. Trigger is not a loss guarantee. Emergency short cover can reduce cash below normal reservation threshold.
- **How do you prove accounting?** Cash across accounts plus fee pool equals initial cash; total signed inventory is zero. Tests cover partial fills, duplicate order, self-trade prevention, reservation and fee conservation. Money uses integer tick-lots.
- **How is concurrency handled?** Single writer processes deterministic serialized events; no parallel exchange mutations. Web dashboard only reads copied summary data under a lock. For multiple instruments, shard exchange state but coordinate account-level risk reservations atomically.
- **What is the fair benchmark?** Separate strategies on identical seeded tapes with identical risk/fees, plus a shared order-book competition with rotating quote insertion priority. Five held-out seeds and seven synthetic scenarios. Not independent real-market evidence; no profit guarantee.
- **What is the actual tournament adapter?** It accepts immutable snapshots and emits quote intents, rejecting duplicate conflicts and stale snapshots. It does not implement an unspecified wire protocol. Official API, fee, order state, instrument/tick metadata and scoring must be provided before integration.
- **Where are the bottlenecks?** Whole-book cleanup, reservation scans, retained order/fill IDs, browser history and repeated JSON copies. Optimize via per-level cancellation structures, incremental reservations, durable replay windows, incremental streaming, instrument sharding. Benchmark actual workloads rather than asserting low latency.
- **What would you change live?** Tune order/position limits via config; alter feature weights and pressure buffer in `strategies.py`; extend tape generation and adapter for new scenario or venue. Explain how to reproduce with a seed and test the new invariant.

## Demonstration flow

1. Run `make run`; point out passing tests, final P&L and zero checked invariant violations.
2. Open `results/arena.html` and replay; show inventory and toxicity changes, halted opponents.
3. Run a different seed/scenario: `PYTHONPATH=src python3 -m sentinelmm run --scenario toxic --seed 987 --steps 1000`.
4. Open risk reservation, partial fill, and emergency reduction tests. Explain why a halt cannot guarantee capped losses.
5. Show the raw paired benchmark and discuss normal-regime underperformance relative to the A-S-inspired baseline, and real-market limitations.
