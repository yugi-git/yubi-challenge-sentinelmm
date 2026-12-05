# Problem 3 – Adversarial Market-Making Agent
Candidate Name: Yugendhiran K  
Institution & Roll Identifier: Vellore Institute of Technology, Vellore Campus | 23BAI0029  
GitHub Repository Link: https://github.com/yugi-git/yubi-challenge-sentinelmm (proposed; verify after upload)  
Target Commit Hash: Pending final commit; exact SHA supplied in coordinator handoff (see docs/SUBMISSION_HANDOFF.md).

## 1. Problem Definition
Market makers earn spreads but face inventory risk, informed traders and toxic order flow. SentinelMM aims to maximize net marked P&L under execution costs and position constraints while adapting to adverse market regimes. Profitability is empirical, not guaranteed.

## 2. Solution Approach with usecase
1. Load configurable risk limits and a reproducible market tape.
2. Observe public prices, depth and past executed order flow; estimate volatility, drift and toxicity.
3. Produce inventory-aware post-only quotes; adjust spread and size asymmetrically.
4. Validate reservations, match by price-time priority, account for fees and monitor drawdown. Halt and attempt reduce-only liquidation when triggered.
5. Compare competing makers using the local leaderboard and held-out scenario benchmarks.

An interpretable causal heuristic avoids training-data leakage and inference overhead; it sacrifices learned nonlinear relationships.

## 3. User Interface Design wherever applicable
CLI displays live rankings. A dependency-free browser terminal streams P&L, order-book depth, fills, inventory, drawdown, fees and toxicity; saved HTML supports replay and JSON export. Rankings use local net marked P&L, not official tournament scoring.

## 4. System Architecture & Technical Approach
Single-writer event loop separates market simulation, immutable snapshots, strategy, risk, exchange and analytics. Integer tick/lot accounting avoids float ledger errors. Heap-backed price levels and FIFO deques give price-time priority; order/account dictionaries support direct lookup and cancellation.

A-S-inspired reservation price r=m−γqσ²τ and half-spread h=max(1,γσ²τ/2+ln(1+γ/κ)/γ), with γ=.012, κ=.35, τ=min(1,remaining/80), EWMA squared price changes σ². SentinelMM shifts center using order-flow/drift/depth pressure and inventory, widens exposed quote sides, reduces sizing and prioritizes passive inventory reduction near horizon. Toxicity is a heuristic score, not calibrated probability. A transport-neutral adapter consumes ordered public snapshots; official wire protocol is unspecified.

## 5. Invariants, Concurrency & Edge Conditions
Serialized commands enforce unique IDs, replay idempotency, no self-trades, non-crossed book, partial-fill conservation, cash-plus-fee and net inventory conservation, and inventory plus outstanding-order bounds. Risk gates order size, cash and submission-time notional. Drawdown halt cancels working orders and only permits bounded reduce-only IOC. Gaps/illiquidity can exceed drawdown trigger; no guaranteed loss cap. Tests cover FIFO, malformed requests, duplicate/cancel replay, reservations, halt/reduction, extreme volatility, empty liquidity, deterministic seeds and causal feature behavior. All 23 tests passed on the candidate’s Mac (0.192s), including read-only telemetry and HTML escaping.

## 6. Empirical Benchmarks & Performance Metrics
Candidate-reported environment: Apple M4 Pro, arm64, 24 GiB RAM, macOS 27.2.1 (26B131), Python 3.14.5. Prior v2 native `make run`: 2.19s on Linux x86_64/Python 3.13.5; Mac end-to-end timing not yet recorded. Synthetic 1,000-event tapes: seven regimes × five held-out seeds (101,202,303,404,505); 35 paired runs per strategy, identical tapes, one fee tick/lot, initial cash 1,000,000 tick-lots, position limit 60. Mean net P&L: Sentinel 8,898.14; fixed 1,400.26; A-S-inspired 1,442.40; aggressive −2,538.91. Sentinel profitable 34/35; beats fixed and A-S 32/35 each. Mean drawdown 423.23 versus 2,648.49 and 2,232.14. Paired mean improvement versus fixed 7,497.89 (descriptive normal 95% interval 4,619–10,377; synthetic dependence limits inference). Mixed shared arena P&L 6,770, inventory zero; no checked invariant violations. Sentinel recorded zero halts across 35 runs and mean 3-step markout of 3.3405 ticks. Raw metrics include unannualized per-event Sharpe, fills and latency.

## 7. Trade-Off Analysis & Scalability Limits
Mac 1k/10k mixed arena: 23,524/24,451 events/s, p50 36.667/38.000µs, p95 62.125/56.042µs, p99 93.125/69.292µs; elapsed 0.042509/0.408988s, zero detected invariant violations. Price heap operations are logarithmic in active levels; FIFO queues amortize stale removal. Cancel-all compaction scans levels, per-account reservation scans open orders, history/idempotency memory grows with events. At larger books or 10× concurrent instruments, use incremental reservation counters, targeted cancellation, bounded replay retention with durable checkpoints, bounded dashboard retention and per-instrument single-writer shards coordinated by atomic account-risk reservations. Synthetic exogenous prices, fixed execution timing and uncalibrated costs limit real-market conclusions. Docker execution verified on the same ARM64 Mac: configured Python 3.13.5 base, 1,000 events, identical four-agent P&L and final inventories, Sentinel drawdown 390, 16,913 events/s, zero detected invariant violations. Base image version pinned; immutable digest and clean-build timing not independently verified. Standard-library-only dependencies. Official Yubi tournament integration awaits its protocol.

## 8. AI Assistance Audit Log (Mandatory)
OpenAI ChatGPT GPT-6.2 generated initial code and tests; Python unittest and CLI runs verified behavior. Initial AI implementation cancelled quotes at the drawdown trigger but stranded inventory; seed-42 arena fixed-spread baseline halted with −60 lots and 26,098 drawdown. Diagnosed missing risk-reducing execution path. Added bounded reduce-only IOC, rejecting wrong-side/oversized reductions, retrying on partial liquidity; regression test verifies partial reduction without reopening risk. Revised same arena ended baseline flat, drawdown 3,103. Candidate reproduced the tests and benchmarks on macOS; code review and technical defense remain necessary.
