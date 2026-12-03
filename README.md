# UPS challenge: Customer Volume Watchtower

**START HERE (10 minutes). You do not need Git or Claude Code to follow this page.**

> **Data & AI Summit, Thu 3 Dec 2026.** Code freeze **14:10**. Pitches from **15:00**: **3.5 min pitch + 3.5 min Q&A**. Awards 16:30.
> **Honest rule of the day: say on every number whether it is SIMULATED or REAL.**

## 1. The challenge
UPS wants a **2027 volume forecast per customer and per service level (1/2/3)**, showing:
- **who grows and who declines, in ABSOLUTE pieces per day** (a +400% on a tiny customer is a trap),
- **who switches service level, and what it does to revenue** (and RPP shifts),
- a **monthly forecast-vs-actual loop** with signals,
- views for **Operations, Engineering, Finance, Marketing**, in a dashboard.

Our product idea: the **Customer Watchtower** (forecast, movers, switching, loop, department briefs). Details: `docs/08-ups-requirements.md`, `docs/10`.

## 2. The three teams
9 people, 3 teams. Each builds the whole pipeline with a different bet; the leader merges the best parts at **13:45**.

| Team | Folder | Bet | Your brief |
|---|---|---|---|
| **T1 Statistics** | `teams/t1/` | best classical forecast, one-sentence method | `teams/t1/CLAUDE.md` |
| **T2 ML** | `teams/t2/` | global ML model (or an honest "ML does not help") | `teams/t2/CLAUDE.md` |
| **T3 Signals & product** | `teams/t3/` | best signals, clearest 90-second demo | `teams/t3/CLAUDE.md` |

**The numbers decide the forecast** (hold-out Jul to Sep 2026). Dashboard and story: the leader picks one owner at 13:45. **Edit only your own `teams/tN/` folder.** Read your team brief now: it says what to beat and what to avoid.

## 3. Get the data and run (Windows PowerShell or any terminal)
The team kit zip (from the group chat) already contains the code **and** the data. Unzip it, open a terminal **inside the unzipped folder**, then:
```bash
pip install -r requirements.txt                              # numpy + pandas
python -m pytest -q starter                                  # optional: all tests pass
python teams/tN/run.py team-data/cube.csv outputs/tN         # replace N with 1, 2 or 3
```
If you got only the data zip: unzip it into the folder named `team-data/` in the repo. Python 3.10 or newer (`py --version` on Windows). Dashboard people also: `pip install -r requirements-app.txt`.

**The data** is in `team-data/` (REAL UPS data, pseudonymised, cleaned once for everybody; UPS allowed sharing it with the team). **Do not clean the raw file yourself** and **do not share these files outside the team.**

| File | What |
|---|---|
| `team-data/cube.csv` | `month, customer, service_level, pieces, revenue`: the file `run.py` reads. 1,000 customers (`C-0001..`) plus `OTHER` |
| `team-data/cube_codes.csv` | same with raw service code `SL01..SL21` |
| `team-data/totals_monthly.csv` | all accounts per month |
| `team-data/calendar.csv` | working days per month (also 2027) |

**History is Jan 2024 to Jun 2026 on purpose**: Jul to Sep 2026 is the scored window. Build your forecast from `team-data/` only (honour system).

## 4. What you must know about the data (changes what you may claim)
1. **Revenue = rate x pieces.** The currency is unconfirmed: say "currency units".
2. **Service levels are a PROXY.** UPS has not told us which of `SL01..SL21` is level 1, 2 or 3; we grouped by price. The sign of the switching effect flips with the mapping. Write **"proxy levels"** on every screen and slide.
3. **`OTHER` is a residual bucket, not a customer.** Never rank it or call it a grower.
4. **Use pieces per day**, not per month (`calendar.csv`); scale with `(days_target / days_last_year) ** 0.78`.
5. **Do not call the rate rise a "price increase"** (Jan to Sep 2026: pieces -1.7%, revenue +10.8%, revenue per piece +12.8%). UPS has not said what the new Dec 2025 file format includes.
6. **Accuracy reality:** total pieces 3.6 to 5% (same month last year x working-day ratio), per customer 30 to 46%. UPS's "3 to 5%" is a **total-level** human figure. **Never compare our per-customer error with it.** The shared engine loses to "same month last year" at total level: beat that, or say you did not.
7. **Attribution is accounting, not causality**: say "associated with".
8. **Never show or guess real account names.** Customers are `C-0001..`.

Everything in detail: `CLAUDE.md` (the full brief) and `docs/12-clean-data.md`.

## 5. The contract (keep it working at all times)
`python teams/tN/run.py team-data/cube.csv outputs/tN` must write to `outputs/tN/`: `forecast.csv` (`month, customer, service_level, pieces, revenue`, future months only), `accuracy.csv` (`level, model_wape, naive_wape`), `signals.json` (keys `periods, movers, switchers, watchlist, bridge_totals, forecast_accuracy, correction_loop, facts, briefs, brief_check`; add keys freely, never rename). Start from `teams/_template/run.py`. Do not edit `starter/`: copy the module you want to change into your team folder.

Test your own forecast without cheating:
```bash
python starter/holdout.py make team-data/cube.csv --months 3 --out-dir outputs/selftest
python teams/tN/run.py outputs/selftest/train_cube.csv outputs/tN_self
python starter/holdout.py score outputs/tN_self/forecast.csv --holdout outputs/selftest/holdout_secret.csv --train outputs/selftest/train_cube.csv
```

## 6. Timeline (local time)
| When | What |
|---|---|
| now to 13:45 | build your bet |
| **13:45** | **merge checkpoint**: leader scores the three forecasts and sees each 90-second demo |
| 13:45 to 14:10 | integrate the winners |
| **14:10** | **FREEZE**: no new features |
| 14:10 to 15:00 | rehearse, record a backup video |
| 15:00 | pitches (3.5 + 3.5 min) |

Stuck more than 10 minutes: tell your captain. A data problem you found helps everyone: tell the leader at once.

## 7. Connect your Claude, upload your work, where things are
**How to connect your Claude to the GitHub repo and upload your result (with and without Git): [docs/13-connect-claude-and-upload.md](docs/13-connect-claude-and-upload.md).** Short version: accept the GitHub invite, `git clone -b claude/gracious-cannon-6tw8np https://github.com/andrecrebelo1/Ups.git`, `cd Ups`, run `claude`, then push only your folder to your team branch `team-tN`. Other docs: [GETTING-STARTED.md](GETTING-STARTED.md), [GIT-CHEATSHEET.md](GIT-CHEATSHEET.md). **Never** add raw files, screenshots, transcripts or decks to the repo.

| Path | What |
|---|---|
| `CLAUDE.md`, `teams/tN/CLAUDE.md` | briefs (read automatically if you use Claude Code in this folder) |
| `STATUS.md` | what is done and open |
| `docs/` | `08` UPS requirements, `10` product idea, `11` bake-off, `12` the clean data |
| `starter/` | the tested shared engine (numpy + pandas) |
| `prototype/` | clickable design target (built on SIMULATED data): open `prototype/index.html` |
| `team-data/` | the data you work from |
| `outputs/` | your generated results (local only) |

## 8. Honest caveats
- The prototype and the engine's first results were built on **simulated** customers; they show the method, not UPS accuracy. The real-data numbers are in `docs/12-clean-data.md`.
- Per-customer forecast error is several times the total error. Report both.
- Optional installs (`dash`, `plotly`, `lightgbm`, Chronos-2) are untested here: smoke-test early.
