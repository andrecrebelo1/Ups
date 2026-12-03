# STATUS: live log for everyone

> Check this first. Branch: `claude/gracious-cannon-6tw8np`. New here? [GETTING-STARTED.md](GETTING-STARTED.md).

## Schedule (Dec 3, Microsoft Schiphol)
Lunch to 13:00 · prototype 13:00-15:00 · **freeze code 14:10** · pitches from 15:00 (**3.5 min + 3.5 min Q&A**) · awards 16:30.

## What UPS wants (summary in [docs/08](docs/08-ups-requirements.md))
Forecast **2027 per customer and service level (1/2/3)**; **who grows or declines in absolute pieces**; **who switches level and the revenue effect**; **monthly forecast-vs-actual loop with signals**; views for **Operations, Engineering, Finance, Marketing**; a dashboard (Dash).

## Done
- [x] Research and methods (`docs/01-07`), UPS requirements, action plan for 4 groups, round-2 questions (`docs/08-10`)
- [x] Onboarding: `GETTING-STARTED`, `GIT-CHEATSHEET`, `TEAM`, a README per group folder; `.gitignore` blocks real data and raw files
- [x] **Customer engine** (`starter/`): simulated customers, absolute-pieces movers + percent trap, service-switch detection, exact revenue bridge (volume · switching · rate), top-down monthly forecast to Dec 2027, 12-month backtest, monthly correction loop, watchlist, department briefs with number check
- [x] `python starter/run_all.py` writes `outputs/forecast.csv`, `accuracy.csv`, `signals.json`
- [x] **Clickable prototype v2** (`prototype/index.html`), the design target for Dash. Opens with the idea in one sentence and has a built-in 6-step **demo guide** (Next button or arrow keys)
- [x] **Local ingest tools:** `starter/profile_data.py` (inspect a raw file without exposing names) and `starter/to_cube.py` (chunked converter, anonymises customers)
- [x] **3-team bake-off:** `teams/` workspaces, `run.py` contract, `starter/holdout.py` blind hold-out scorer
- [x] 39 tests: `python -I -m unittest discover -s starter -p 'test_*.py'`

## REAL data is ready: read [CLAUDE.md](CLAUDE.md), then [docs/12-clean-data.md](docs/12-clean-data.md)
**The team data pack is in git: [`team-data/`](team-data/README.md)** (private repo; pseudonymised real UPS data, UPS allowed sharing with the team). Cleaned once by `starter/clean_data.py`, verified by two independent re-computations from the raw file (conservation PASS; totals and cube rebuilt from raw match; byte-identical rebuilds). **`team-data/` stops at 2026-06 on purpose** (bake-off training window). The raw Excel (`data/raw.xlsx`) and the full cleaned files (`data/clean/`, to 2026-09) are **also in git** (leader decision), so scoring on Jul to Sep 2026 is an **honour system**: forecasts must be built from `team-data/` only. Rebuilt with `python starter/make_team_pack.py`.
- Each team has a brief for its Claude: root [CLAUDE.md](CLAUDE.md) plus `teams/t1/CLAUDE.md`, `teams/t2/CLAUDE.md`, `teams/t3/CLAUDE.md`.
- **Levels are a PROXY** (21 codes `SL01..SL21`, UPS has not mapped them). Revenue = rate x pieces. Data ends 2026-09 (Oct 2026 partial, dropped).
- **The shared engine loses to "same month last year" at total level on real data** (8.9% vs 6.5%, full data): retune before claiming anything. Realistic total-level error is about 3.6-5% with the day-count method; per customer 19-46%.
- **Correction (3 Dec):** an earlier full-data revenue forecast of +11.8% was wrong. A customer x level cell with 14 pieces and a big one-off charge had a "rate" of 29,631. Fixed (`MIN_PRICE_PIECES`); the correct full-data 2027 forecast is **pieces +5.9%, revenue +4.6%**.
- **Known baseline weakness:** the growth clip (0.4 to 2.0) forecasts a collapsed customer at 40% of last year. T1 may fix it.

## Results so far (SIMULATED data: shows the machinery, not UPS accuracy)
| | Model | Naive (same month last year) |
|---|---|---|
| Total error | 2.2% | 6.1% |
| Per customer | **15.0%** | 20.5% |
| Per customer × level | 18.5% | 26.1% |

Correction loop: per-customer error 15.4% → 12.6%. Engine found 8 of 8 planted stories (we planted them).

## Team status (captains update this via the leader). Plan: [docs/11](docs/11-three-teams-bakeoff.md)
| Team | Main bet | Status | Next |
|---|---|---|---|
| T1 Statistics | Best classical forecast | not started | Check data, tune baseline |
| T2 ML | Global ML model | not started | Smoke-test lightgbm, build features |
| T3 Signals & product | Best signals + clearest demo | not started | Validate signals on real data, tighten the demo |
| Leader + volunteer | Shared cube and hold-out | in progress | `profile_data.py` then `to_cube.py` then `holdout.py make` |

## Open questions (answers go here)
1. Data: **monthly, Jan 2024 to Oct 2026 (Oct partial), pseudonymised** (from the file). Still unanswered: meaning of the 21 service codes vs levels 1/2/3, what the new format from Dec 2025 includes, currency. See docs/12 section 6
2. Accuracy target and "worth watching" threshold → **partly answered:** today's human forecasting is about **3-5% error** (relayed by the leader). **Not yet known:** at which level (total? per customer?), which horizon (next month? full year?), which metric (WAPE, MAPE, bias). "Worth watching" threshold still unanswered. Do NOT compare our 15% per-customer error to this 3-5% until the level is confirmed.
3. How a service switch shows in their data → _unanswered_

## What the real file looks like (from the profile, leader-confirmed with UPS)
- Columns A-L: Year, Month, Account Name, Cd, Package Quantity, ADV, Package Actual Weight, Package Billed Weight, OC CD, Distance, RPP ¥, Billing Serv Commitment Typ Desc.
- **UPS said to ignore columns D, G, H and J** (constant placeholder values: they only invite shortcuts). I (OC CD) is also constant. `to_cube` already reads only the columns we name, so nothing to change.
- Monthly data (Year + Month). Service is **19 text values, not 1/2/3** (mapping to 1/2/3 still unanswered). Tens of thousands of accounts (use `--top N`). Negative quantities = credits. `RPP ¥` looks like total revenue, currency yen/yuan (to confirm). `ADV` probably average daily volume (to confirm).

- **Data sharing:** UPS confirmed (via the leader) that the data may be used and shared with the team. Share on a PRIVATE channel (OneDrive/Teams/Drive), never in the repo. Share one cube built by the leader, not 8 different cubes. `customer_map.csv` stays with the leader.

## Watch-outs
- **No raw material and no real UPS data in the repo.** `data/` and `outputs/` are git-ignored.
- Per-customer error is several times the total error: report both.
- New and lost customers are not predicted ("existing customers only").
- Optional installs (`dash`, `plotly`, `lightgbm`, Chronos-2) are **not tested** here: smoke-test early.
- The simulated data was built with the stories the engine finds: do not claim real accuracy.
- Judging criteria unknown: ask the organizers.

## Commands
```bash
python starter/synth_customers.py      # simulated cube -> data/cube.csv
python starter/run_all.py              # forecast, accuracy, signals -> outputs/
python starter/run_all.py data/your_file.csv
python -I prototype/build_data.py && python -I prototype/assemble.py
```
