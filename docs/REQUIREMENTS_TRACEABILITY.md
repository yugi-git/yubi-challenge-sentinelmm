# Assignment requirements traceability

| Assignment criterion | Implementation / evidence | Status |
|---|---|---|
| Profitable quoting, adverse selection and toxic flow | `strategies.py`; paired held-out `benchmarks/benchmark.json` | Implemented and measured on synthetic data |
| Head-to-head trading / tournament | `simulator.py`, `dashboard.py`, `adapter.py` | Local shared-book tournament implemented; official protocol pending |
| README, SUBMISSION, Dockerfile/pinned setup, src, tests | Repository root and directories | Present |
| One-command end-to-end in 180s | `make run`, `benchmarks/sample-run.txt` | Native run verified 2.04s; Docker unverified |
| Strict dependency pinning | Standard library only; Python 3.13.5 patch-pinned Docker base | No external Python packages; immutable image digest pending |
| Unit, edge and invariant tests | `tests/`; automated execution in Makefile and Dockerfile | 23 passed (including frontend telemetry tests) |
| Dynamic/adversarial generalization | Seven regimes, seeded stochastic tapes, 35 held-out pairs per baseline | Executed; no claim beyond synthetic workload |
| All eight technical report sections, 800 words max | `SUBMISSION.md` | Under 800 whitespace-delimited words including header, before personal details |
| Quantitative measurements and 10× bottlenecks | `benchmarks/benchmark.json`, report sections 6–7 | Measured; remediation proposed |
| AI assistance audit including flawed logic and fix | Report section 8, regression test | Genuine observed issue recorded |
| Candidate name, roll, URL and exact frozen SHA | `docs/SUBMISSION_HANDOFF.md` | Requires candidate details, actual GitHub push and external frozen SHA |
| Deadline and no post-cutoff commits | Handoff instructions | Candidate responsibility |
| Technical defense | `docs/TECHNICAL_DEFENSE.md` | Prepared; candidate must understand and rehearse |

The document contains illustrative references to inconsistent problem numbers; the project follows the actual Problem 3 title and mandates. Local simulator settings and leaderboard scoring are design assumptions, not Yubi tournament specifications.
