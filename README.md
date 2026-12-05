# SentinelMM — Adversarial Adaptive Market-Making Engine

**VIT × Yubi Engineering Campus Challenge | Problem 3**

SentinelMM is a self-contained, deterministic market-making prototype with a price-time priority exchange, inventory-aware adaptive quoting, adversarial order flow, pretrade reservations, emergency risk reduction, and a local tournament leaderboard. All prices and money accounting use integer ticks/lots. The implementation is deliberately standard-library-only; no data downloads, API keys, model services, or network dependencies are needed to execute the local sample. The dashboard streams a real-time synthetic market simulation; it does not consume live exchange data or execute real-money orders.

## Quick start

Requires Python **3.13.5** (reference runtime) and Make. Native execution through Make was also verified on Python 3.14.5; the package metadata targets Python 3.13.x. No package installation is needed. From the repository root:

```sh
make run
```

Runs the automated tests, then a seeded 1,000-event shared-book tournament. Outputs terminal standings, `results/arena.json` and a self-contained browser dashboard `results/arena.html`. Open the HTML file in a browser for replay. On Windows without Make, from PowerShell:

```powershell
$env:PYTHONPATH = 'src'
python -m unittest discover -s tests -v
python -m sentinelmm run --live
```

Optional one-command container build and execution (Docker must be installed):

```sh
docker build -t sentinelmm:1.0 . && docker run --rm sentinelmm:1.0
```

The Dockerfile uses `python:3.13.5-slim-bookworm`, runs the automated tests during image construction and executes the sample tournament at container startup. The candidate verified container execution on Apple M4 Pro (ARM64): 6,770 net P&L, zero detected invariant violations and 16,913 events/sec, matching the native sample standings. The v2 native `make run` completed in 2.19 seconds in the development environment. The base tag is version-pinned but mutable; immutable digest pinning and cold-build timing remain unverified. A cold image pull depends on network speed.

## Commands

| Command | Purpose |
|---|---|
| `make run` | Test + end-to-end sample tournament |
| `make test` | Unit, edge, adversarial and invariant tests |
| `make benchmark` | 140 isolated strategy runs (35 paired comparisons per baseline) plus 1×/10× arena scaling; writes `results/benchmark.json` |
| `make serve` | Start live leaderboard at http://127.0.0.1:8080; open the browser to begin the actual simulation |

Custom workload (Linux/macOS):

```sh
PYTHONPATH=src python3 -m sentinelmm run --scenario toxic --seed 2027 --steps 5000 --live
PYTHONPATH=src python3 -m sentinelmm run --config config/default.json --scenario crash --out results/crash
```

Scenarios: `normal`, `trend`, `toxic`, `crash`, `illiquid`, `volatile`, `mixed`. Config controls position/order limits, fee, initial cash, drawdown trigger and order-entry notional cap. A seed reproduces market data, fills, and P&L; wall-clock measurements vary. In the browser live mode the server deliberately paces events for visibility, not performance. Reloading shows current state; restart the server for another tournament.

## Live trading dashboard

The enhanced browser terminal includes five session KPIs, responsive charts, actual resting order-book depth, the latest matched fills, risk utilization, execution fees, and a leaderboard ranked by net P&L. Use the event slider to inspect past events, **Follow latest** to return to the newest snapshot, **Play replay** to animate recorded events, and **Export viewed history** to save JSON. Chart tabs change the displayed window. The UI never submits orders or changes the strategy. The `/state?since=N` endpoint sends only new snapshots (without `since`, it returns the complete history). All HTML/CSS/JS is local, with no CDN or added dependency. The displayed feed is synthetic, not exchange data. The order book represents remaining orders at the end of each event. The toxicity score is heuristic, not a calibrated probability.

The original strategy benchmark is unaffected by optional display telemetry; the benchmark uses `trace=False` and no callback. Browser replay uses the newer enriched snapshots. See `benchmarks/frontend-verification.txt` for v2 checks.

## Architecture and event flow

```mermaid
flowchart TD
    T[Seeded market tape] --> B[Background liquidity + adversarial flow]
    B --> E[Price-time priority exchange]
    E --> V[Public market and account snapshot]
    V --> F[EWMA features / toxicity]
    F --> S[SentinelMM quoting policy]
    V --> C[Fixed / A-S-inspired / aggressive policies]
    S --> R[Pretrade risk and order reservation]
    C --> R
    R --> E
    E --> L[Integer cash / inventory / fee ledger]
    L --> H[Drawdown halt and reduce-only unwind]
    H --> E
    L --> A[Metrics / leaderboard / browser replay]
```

1. Mark inventory at the current public reference price; cancel stale maker/background orders.
2. Refresh background book, perform any pending emergency unwind, and obtain an immutable snapshot (best prices/depth, prior executed external flow, remaining horizon).
3. All competing policies calculate quotes from that same snapshot. Rotating priority avoids always giving one policy first placement. The matching engine validates each order and rejects crossing post-only orders.
4. Noise, momentum, or informed adversaries send marketable IOC orders. The informed adversary can see a future simulated price shock; maker policies cannot. Background prices are exogenous; this is a controlled synthetic market, not a calibrated exchange model.
5. Execute at resting price, update ledgers, check exposure and drawdown, cancel risk-increasing orders on halt, attempt bounded reduce-only IOC unwind. Check invariants; publish metrics.

## Mathematical approach

Let `m` be the public reference mid in ticks, `q` signed inventory, `sigma²` EWMA squared price increments, `tau=min(1, remaining_steps/80)`, `gamma=.012`, `kappa=.35` (illustrative synthetic-model parameters). The A-S-inspired policy uses reservation price `r=m-gamma*q*sigma²*tau` and half-spread `h=max(1, gamma*sigma²*tau/2+log(1+gamma/kappa)/gamma)`. These are discrete-event approximations inspired by Avellaneda–Stoikov, not a calibrated continuous-time optimal control solution.

SentinelMM augments these with EWMA signed executed flow, EWMA price drift, and displayed depth imbalance. Weighted normalized pressure `p` lies in [-1,1]; heuristic toxicity `z` lies in [0,1] and is not a probability. Shift center by `2.5*p*sigma - 5*q/limit`; widen half-spread by `0.5*sigma+4*z`, then add side-specific adverse-selection buffers. Reduce quote sizes with toxicity and inventory; suppress risky side above toxicity threshold. During the final 29 steps, only inventory-reducing passive quotes are emitted. Quote prices are rounded outwards and clipped to public non-crossing boundaries. Position reservations in the exchange remain authoritative even if the policy errs.

The fixed baseline uses a constant 3-tick half-spread; aggressive uses 1 tick. The A-S-inspired baseline uses the same base reservation formula without Sentinel-specific features. All share the same risk configuration and execution mechanism. No ML training or external model is needed; the chosen heuristic is interpretable and cheap. Parameters were set during development on synthetic scenarios (seed 42); held-out seeds were subsequently evaluated. No claim of real-market calibration or future profit.

## Invariants and risk semantics

- Unique immutable order ID, idempotent exact replay, conflicting reuse rejected; duplicate cancel is harmless.
- Price-time priority, no self-fills, no crossed resting book, IOC remainder never rests.
- Integer cash conservation including fee pool, net inventory conservation, no order overfill.
- Position bounds cover current inventory **plus outstanding same-side orders**, including partial fills. Single writer serializes command order; no shared exchange mutation across threads.
- Drawdown threshold triggers a latched halt and cancel-all; only bounded IOC orders that strictly reduce existing exposure are permitted afterward. They can be partially filled or fail due to liquidity, and losses can exceed the trigger during gaps. It is not a guaranteed loss ceiling.
- Cash reservation on normal buys; shorting bounded by position. The notional limit is a submission-time check, not a guarantee against subsequent market repricing. Emergency short cover can consume cash after a gap; no leverage/margin model is claimed.

## Empirical benchmarks

See [`benchmarks/benchmark.json`](benchmarks/benchmark.json), [`benchmarks/sample-run.txt`](benchmarks/sample-run.txt), and [`benchmarks/benchmark-run.txt`](benchmarks/benchmark-run.txt). `make benchmark` regenerates results. Held-out seeds: 101, 202, 303, 404, 505; seven synthetic regimes, 1,000 events each, four strategies evaluated separately on the same tapes. Shared-arena ranking is a separate experiment and reflects genuine price-time competition.

| Agent | Mean P&L (ticks × lots) | Mean max drawdown | Profitable runs |
|---|---:|---:|---:|
| SentinelMM | 8,898.14 | 423.23 | 34/35 |
| Fixed spread | 1,400.26 | 2,648.49 | 15/35 |
| A-S-inspired | 1,442.40 | 2,232.14 | 11/35 |
| Aggressive | -2,538.91 | 3,090.57 | 1/35 |

SentinelMM beat fixed and A-S-inspired in 32/35 paired runs each, not every run (e.g., A-S-inspired has higher mean P&L in normal regime). P&L is marked at the final reference mid, net of execution fees; residual inventory is not assumed liquidated. Three-step markout is maker-side signed future-mid minus fill price, quantity-weighted, excluding unavailable future observations. Sharpe is mean/stdev of per-event equity returns on initial cash, unannualized; undefined if zero variance. Fill rate is passive maker executed lots divided by accepted posted lots. Timing is local event-processing latency including invariants, not network or exchange round-trip latency. See report for assumptions and scalability.

### Shared-book tournament (seed 42, mixed regime, 1,000 events)

| Rank | Agent | Net P&L (ticks × lots) | Final inventory | Max drawdown | Halted |
|---:|---|---:|---:|---:|---|
| 1 | SentinelMM | 6,770 | 0 | 390 | No |
| 2 | A-S-inspired | -2,536 | 0 | 2,883 | Yes |
| 3 | Fixed spread | -2,681 | 0 | 3,103 | Yes |
| 4 | Aggressive | -2,766 | 0 | 2,969 | Yes |

Native and Docker executions reproduced these standings. The local arena is distinct from the official Yubi tournament.

### Native performance and scalability

Candidate-reported benchmark environment: Apple M4 Pro (ARM64), 24 GiB RAM, macOS 27.2.1 (build 26B131), Python 3.14.5. All 23 automated tests passed in 0.192 seconds.

| Metric | 1,000 events | 10,000 events |
|---|---:|---:|
| Elapsed time (s) | 0.042509 | 0.408988 |
| Events/sec | 23,524.22 | 24,450.61 |
| P50 latency (µs) | 36.667 | 38.000 |
| P95 latency (µs) | 62.125 | 56.042 |
| P99 latency (µs) | 93.125 | 69.292 |
| Detected invariant violations | 0 | 0 |

SentinelMM recorded no halts across the 35 isolated synthetic runs, with a mean three-step markout of 3.3405 ticks. These measurements characterize this simulator and workload, not live-market profitability or exchange latency. At higher order counts, reservation scans, cancel-all compaction and retained event history are expected bottlenecks; see [SUBMISSION.md](SUBMISSION.md) for proposed scaling improvements.

## Repository map

- `src/sentinelmm/models.py`: domain models and risk config
- `exchange.py`: matching, idempotency, reservations, ledger and invariants
- `strategies.py`: baseline and adaptive market-making policies
- `simulator.py`: causal adversarial tapes and tournament orchestration
- `adapter.py`: transport-neutral official-tournament policy interface
- `benchmark.py`, `dashboard.py`, `__main__.py`: evaluation, visualization, CLI
- `src/sentinelmm/arena.html`: dependency-free trading dashboard and replay controls
- `tests/`: executable tests, `config/`: risk parameters, `benchmarks/`: measured evidence
- `SUBMISSION.md`: required engineering report; `docs/`: defense and submission handoff

## Official tournament integration

The PDF confirms automatic participation but does not provide wire protocol, market data schema, order types, scoring rules, fees or limits. `TournamentAdapter` maps ordered public snapshots to quote intents, deduplicates snapshots, rejects conflicting or out-of-order data, and does not assume an endpoint. Once official details arrive, implement the transport, instrument/tick normalization, acknowledgement/fill reconciliation, cancellation and external risk enforcement. Never use the synthetic simulator as a real-money trading connection. The local leaderboard ranks by final marked P&L, **not official scoring**.

## Submission

- **Challenge:** VIT × Yubi Engineering Campus Challenge
- **Problem Statement:** Problem 3 – Adversarial Market-Making Agent
- **Project:** SentinelMM
- **Candidate:** Yugendhiran K
- **Institution:** Vellore Institute of Technology, Vellore Campus

The technical report, architectural decisions, empirical benchmarks, system invariants and AI assistance audit are documented in [SUBMISSION.md](SUBMISSION.md). Supporting evidence is available in [benchmarks/](benchmarks/), with additional design details in [docs/](docs/).
