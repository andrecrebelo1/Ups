# CLAUDE.md: read this first (every Claude session)

You are helping the student team at the **Data & AI Summit** (Microsoft Schiphol, 3 Dec 2026). **Code freeze 14:10 local, pitches from 15:00 (3.5 min pitch + 3.5 min Q&A), awards 16:30.** Be direct and honest with your human: say what is solid, say plainly what is weak, no flattery. Short, skimmable answers.

**We are ONE team** (no sub-teams). The leader decides who works on what. Work areas, for orientation only: **forecast**, **signals/insights**, **dashboard**, **story/pitch**.

## 1. The challenge (UPS)
A **customer-level volume forecast for 2027**, per customer x service level (1/2/3), that shows:
- **growers and decliners in ABSOLUTE pieces per day** (a +400% on a tiny customer is a trap; rank by pieces/day),
- **service-level switching** and its **revenue effect**, and **RPP** (revenue per piece) shifts,
- a **monthly forecast-versus-actual loop** with signals,
- **four department views**: Operations, Engineering, Finance, Marketing,
- shown in a dashboard (Dash). Product name: "Customer Volume Watchtower".

Details: `docs/08-ups-requirements.md`. Current state: `STATUS.md`.

## 2. The data: ONE file
**`data/cube.csv`** is the single cleaned data file (REAL UPS data, pseudonymised; UPS allowed sharing it with the team). Monthly, **2024-01 to 2026-09**, columns `month, customer, service_level (1/2/3), pieces, revenue`. 1,000 individual customers `C-0001..` plus `OTHER`. Cleaned once for everybody: **do not clean the raw file yourself** and do not use `data/raw.xlsx` for analysis. What was done and what you may claim: **`docs/12-clean-data.md`**.

`python starter/run_all.py` reads `data/cube.csv` by default and writes `outputs/forecast.csv`, `accuracy.csv`, `signals.json`.

### Facts you must know (they change what you may claim)
1. **Revenue = RPP x pieces.** RPP is a rate per piece. The currency is unconfirmed: write "currency units", not "$".
2. **Service levels are a PROXY.** UPS has not told us how SL01..SL21 map to levels 1/2/3; we grouped codes by price. The *sign* of the switching effect flips with the mapping. Write **"proxy levels"** on every screen and slide. Never present switching revenue as a fact.
3. **`OTHER` is a residual bucket, not a customer** (8 to 12% of pieces, about 20% of revenue). Never rank it, never call it a grower.
4. **Use pieces per day, not pieces per month.** Working days per month: `starter/calendar_days.py` (2027 table in `docs/12` section 5). Volume reacts less than one-for-one: scale with `(days_target / days_last_year) ** 0.78`. (The shared engine still uses plain Monday to Friday days: a known gap.)
5. **Dec 2025 mixes two file formats** (about 12% of that month's pieces are extra "new-format" rows at a higher rate). For a Dec-based seasonal forecast, be careful: see `docs/12` section 4.
6. **Jan to Sep 2026 vs 2025:** pieces about -1.7%, revenue about +10.8%, weighted rate about +12.8% (like-for-like +9.9%). **Do not call it a "price increase"**: UPS has not said what the new file format includes. Say "revenue per piece rose".
7. **Accuracy reality** (real data, 12-month rolling backtest): total pieces **3.6 to 5%** (last year's same month x working-day ratio); top-10 accounts about 19%; top-100 33%; top-1,000 40%. UPS's "3-5% human error" is almost certainly **total level**. **Never compare our per-customer error with it.** The shared baseline engine loses to "same month last year" at total level (8.9% vs 6.5%): **beat that, or say you did not.** Known baseline weakness: the growth clip (0.4 to 2.0) forecasts a collapsed customer at 40% of last year.
8. Credits (negative quantities) exist and are netted. New customers cannot be predicted; say so.
9. Largest ten movers explain about 77% of the net change; service switching is real at account level but small in aggregate.

## 3. HARD RULES
- **Say SIMULATED or REAL on every number, chart and slide.** Never present simulated accuracy as UPS accuracy. Never invent UPS numbers.
- **Attribution is accounting, not causality.** Say "associated with", never "caused by".
- **Never print or guess real account names.** `customer_map.csv` (C-id to real name) does not exist in this repo and must never be asked for, built or committed. Show `C-0007`, not a name.
- **The only data in git is `data/cube.csv` and `data/raw.xlsx`.** Never add more data, raw files, transcripts, recordings, screenshots, `.pdf` or decks. The repo is **private**: do not make it public, do not paste data into chats, issues, artifacts or other services.
- **Do not create pull requests.** Work on **your own branch** `work-<yourname>` and in **your own folder** `work/<yourname>/` (create it by copying `teams/_template/`). Push only there: `git add work/<yourname>`, `git commit`, `git push -u origin work-<yourname>`. Never `git add -A`, never force-push, never push to someone else's branch or to `claude/gracious-cannon-6tw8np` (leader only). Get leader updates: `git fetch origin claude/gracious-cannon-6tw8np`, then `git merge origin/claude/gracious-cannon-6tw8np`. Guide with no-Git and web routes: `docs/13-connect-claude-and-upload.md`.
- Do not edit `starter/` directly (copy the module into your own folder and change it there); `docs/`, `STATUS.md`, `README.md` belong to the leader.
- Commit messages end with:
  ```
  Co-Authored-By: Claude <noreply@anthropic.com>
  ```
- **Test before you claim.** If a test or backtest fails, say so with the numbers. Do not skip or weaken a test to get green.

## 4. Test a forecast without fooling yourself
```bash
python starter/holdout.py make data/cube.csv --months 3 --out-dir outputs/selftest     # hides the last 3 months, for YOUR test only
python teams/_template/run.py outputs/selftest/train_cube.csv outputs/self                # or your own run.py
python starter/holdout.py score outputs/self/forecast.csv --holdout outputs/selftest/holdout_secret.csv --train outputs/selftest/train_cube.csv
```
Always `--out-dir outputs/...`, never `data/`. Rolling-origin validation only, never a random split. Report per-customer **and** total error, and compare with "same month last year".

## 5. Output contract (keep `python teams/_template/run.py CUBE.csv OUT_DIR` style entry points working)
| File | Keys / columns |
|---|---|
| `forecast.csv` | `month, customer, service_level, pieces, revenue` (future months only) |
| `accuracy.csv` | `level, model_wape, naive_wape` |
| `signals.json` | `periods, movers{growers,decliners,pct_trap}, switchers, watchlist, bridge_totals, forecast_accuracy, correction_loop, facts, briefs, brief_check` (add keys freely, never rename these) |

## 6. Setup (5 minutes)
```bash
git clone -b claude/gracious-cannon-6tw8np https://github.com/andrecrebelo1/Ups.git && cd Ups
pip install -r requirements.txt            # numpy + pandas + pytest (Dash and plotly only for the dashboard: requirements-app.txt)
python -m pytest -q starter                # expect: all pass
python starter/run_all.py                  # reads data/cube.csv
```
The user runs Windows/PowerShell: give PowerShell-friendly commands. Tools: **numpy and pandas** for the forecast engine unless the leader says otherwise.

## 7. Where things are
| Path | What |
|---|---|
| `data/cube.csv` | **the one cleaned data file** |
| `STATUS.md` | what is done and open (leader updates) |
| `docs/08` | what UPS asked for |
| `docs/10` | the "Watchtower" product idea |
| `docs/12` | the clean data: rules, caveats, 2027 working days |
| `docs/13` | connect your Claude to GitHub and push your work |
| `starter/` | the tested shared engine (`run_all.py`, `customer_forecast.py`, `customer_analysis.py`, `customer_briefs.py`, `holdout.py`, `calendar_days.py`, `clean_data.py`) |
| `prototype/` | clickable design target (built on SIMULATED data) |
| `teams/_template/run.py` | a working starting point to copy |

## 8. Timeline (local time)
| When | What |
|---|---|
| now to 14:10 | build; the leader merges good work as it arrives |
| **14:10** | **freeze**: no new features |
| 14:10 to 15:00 | rehearse; record a backup video |
| 15:00 | pitches (3.5 min + 3.5 min Q&A) |

## 9. If you are stuck
More than 10 minutes blocked: tell the leader. A data problem you found helps everybody: tell the leader at once so it goes in `docs/12`.
