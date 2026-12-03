# CLAUDE.md: read this first (every team, every Claude session)

You are helping a student team at the **Data & AI Summit** (Microsoft Schiphol, 3 Dec 2026). **Code freeze 14:10 local, pitches from 15:00, awards 16:30.** Each pitch is **3.5 min + 3.5 min Q&A** (confirmed by the leader). Be direct and honest with your human: say what is solid, say plainly what is weak, no flattery. Short, skimmable answers.

## 1. The challenge (UPS)
A **customer-level volume forecast for 2027**, per customer x service level (1/2/3), that shows:
- **growers and decliners in ABSOLUTE pieces per day** (a +400% on a tiny customer is a trap; rank by pieces/day),
- **service-level switching** and its **revenue effect**, and **RPP** (revenue per piece) shifts,
- a **monthly forecast-versus-actual loop** with signals,
- **four department views**: Operations, Engineering, Finance, Marketing,
- shown in a dashboard (Dash). Product name: "Customer Volume Watchtower".

Details: `docs/08-ups-requirements.md`. Current state and decisions: `STATUS.md`.

## 2. The three teams (bake-off)
9 people, 3 teams, each builds the whole pipeline with a different bet; the **leader** merges the best parts at the **13:45 checkpoint**. Plan: `docs/11-three-teams-bakeoff.md`. Your team folder has its own `CLAUDE.md`: read it right after this file.

| Team | Folder | Bet |
|---|---|---|
| T1 Statistics | `teams/t1/` | best classical forecast |
| T2 ML | `teams/t2/` | global ML model |
| T3 Signals & product | `teams/t3/` | best signals and clearest demo |

**The numbers decide the forecast** (blind hold-out). The dashboard and the story each get **one owner** (the leader picks); other teams contribute at most 2 or 3 specific features. No ego after the checkpoint.

## 3. The data (REAL, pseudonymised)
Real UPS data, monthly, **2024-01 to 2026-09**, about 125,000 accounts, already **cleaned once for everybody**. Do **not** clean the raw file yourself. Read **`docs/12-clean-data.md`** (what was done, what you may and may not claim).

**Your data is in `team-data/`** (in git, private repo):

| File | Content |
|---|---|
| `cube.csv` | `month, customer, service_level (1/2/3), pieces, revenue`. **The contract file.** 1,000 individual customers `C-0001..` plus `OTHER` |
| `cube_codes.csv` | same, with raw service code `SL01..SL21` instead of level |
| `totals_monthly.csv` | **all accounts** per month: pieces, revenue, accounts, plus new-format columns |
| `calendar.csv` | working days per month (including 2027) |
| `PACK.json`, `cleaning_report.txt` | checksums, every cleaning rule and its effect |

**`team-data/` stops at 2026-06 on purpose**: it is the training window of the bake-off (the scored months are Jul to Sep 2026).

**Also in git (leader decision, private repo):** `data/raw.xlsx` (the UPS Excel file, pseudonymised) and `data/clean/` (the full cleaned files to 2026-09; same format). `data/data.csv` (142 MB) is not in git: `python starter/xlsx_to_csv.py data/raw.xlsx` rebuilds it.

**HONOUR RULE for the bake-off:** the full data (to 2026-09) and the raw Excel are also in `data/` in this repo, so the Jul to Sep 2026 months are NOT hidden any more. **Your forecast must be built from `team-data/cube.csv` only** (history to 2026-06). Reading Jul to Sep 2026 from `data/` for your model voids your score and the leader will say so on stage. `data/clean/` is for exploration and for the final full-cube run after the checkpoint.

### Facts you must know (they change what you may claim)
1. **Revenue = RPP x pieces.** RPP is a rate per piece. The currency is unconfirmed: write "currency units", not "$".
2. **Service levels are a PROXY.** UPS has not told us how SL01..SL21 map to levels 1/2/3; we grouped codes by price. The *sign* of the switching effect flips with the mapping. Write **"proxy levels"** on every screen and slide. Never present switching revenue as a fact.
3. **`OTHER` is a residual bucket, not a customer.** Never rank it, never call it a grower. It is 8 to 12% of pieces but about 20% of revenue.
4. **Use pieces per day, not pieces per month.** Working days per month: `calendar.csv`. Volume reacts less than one-for-one: scale with `(days_target / days_last_year) ** 0.78`.
5. **Dec 2025 has two file formats mixed** (about 12% of that month's pieces come from extra "new-format" rows at a higher rate). For Dec-based seasonality use `pieces - pieces_new_format` from `totals_monthly.csv`, or show both.
6. **Jan to Sep 2026 vs 2025:** pieces about -1.7%, revenue about +10.8%, weighted rate about +12.8% (like-for-like +9.9%). **Do not call it a "price increase"**: UPS has not said what the new file format includes.
7. **Accuracy reality** (real data, 12-month rolling backtest): total pieces **3.6 to 5%** (last year's same month x working-day ratio); top-10 accounts about 19%; top-100 33%; top-1,000 40%. UPS's "3-5% human error" is almost certainly **total level**. **Never compare our per-customer error with it.** The shared baseline engine loses to "same month last year" at total level (8.9% vs 6.5%): **beat that, or say you did not.**
8. Credits (negative quantities) exist and are netted. New customers cannot be predicted; say so.

## 4. HARD RULES
- **Say SIMULATED or REAL on every number, chart and slide.** Never present simulated accuracy as UPS accuracy. Never invent UPS numbers.
- **Attribution is accounting, not causality.** Say "associated with", never "caused by".
- **Never print or guess real account names.** `customer_map.csv` (C-id to real name) does not exist in this repo and must never be asked for, built or committed. Show `C-0007`, not a name.
- **Do not add raw files, transcripts, recordings, screenshots, `.xlsx`, `.pdf` or decks to the repo.** The only data in git is `team-data/` and `data/` (`raw.xlsx`, `clean/`); never add more. The repo is **private**: do not make it public, do not paste data into chats, issues, artifacts or other services.
- **Do not create pull requests.** Work on your **team branch** `team-t1`, `team-t2` or `team-t3` (create it once: `git switch -c team-tN`) and push only there: `git add teams/tN`, `git commit`, `git push -u origin team-tN`. Never `git add -A`, never force-push, never push to another team's branch or to `claude/gracious-cannon-6tw8np` (leader only). Get leader updates with `git fetch origin claude/gracious-cannon-6tw8np` then `git merge origin/claude/gracious-cannon-6tw8np`. Full guide, including no-Git and web routes: `docs/13-connect-claude-and-upload.md`. Also write `teams/tN/RESULT.md` (template in that guide).
- **Edit only your own folder** (`teams/tN/`). Never edit `starter/` (copy the module into your folder and change it there). `models/`, `insights/`, `app/`, `pitch/`, `STATUS.md`, `TEAM.md` and `docs/` belong to the leader.
- Commit messages end with:
  ```
  Co-Authored-By: Claude <noreply@anthropic.com>
  ```
- **Test before you claim.** If a test or backtest fails, say so with the numbers. Do not skip or weaken a test to get green.

## 5. The contract (do not break it)
```bash
python teams/tN/run.py team-data/cube.csv outputs/tN
```
must write to `outputs/tN/`:

| File | Keys / columns |
|---|---|
| `forecast.csv` | `month, customer, service_level, pieces, revenue` (future months only) |
| `accuracy.csv` | `level, model_wape, naive_wape` |
| `signals.json` | `periods, movers{growers,decliners,pct_trap}, switchers, watchlist, bridge_totals, forecast_accuracy, correction_loop, facts, briefs, brief_check` (add keys freely, never rename these) |

The leader runs this same command on every team's folder at 13:45. Keep it working at all times.

## 6. Setup (5 minutes)
```bash
git clone -b claude/gracious-cannon-6tw8np https://github.com/andrecrebelo1/Ups.git && cd Ups
pip install -r requirements.txt            # numpy + pandas (Dash and plotly only for the dashboard: requirements-app.txt)
python -m pytest -q starter                # expect: all pass
python teams/tN/run.py team-data/cube.csv outputs/tN
```
The user runs Windows/PowerShell: give PowerShell-friendly commands when you give commands. Tools: **numpy and pandas only** for the forecast engine unless your team's CLAUDE.md says otherwise.

## 7. Where things are
| Path | What |
|---|---|
| `STATUS.md` | what is done and open (leader updates) |
| `docs/08` | what UPS asked for |
| `docs/10` | the "Watchtower" product idea |
| `docs/11` | the 3-team bake-off and how each part is judged |
| `docs/12` | the clean data, rules, caveats |
| `docs/13` | connect your Claude to GitHub, push your work, `RESULT.md` template |
| `starter/` | the tested shared engine (`run_all.py`, `customer_forecast.py`, `customer_analysis.py`, `customer_briefs.py`, `holdout.py`, `calendar_days.py`, `clean_data.py`) |
| `prototype/` | a clickable design target (built on SIMULATED data) |
| `teams/_template/run.py` | the working starting point for a team |

## 8. Timeline (local time)
| When | What |
|---|---|
| now to 13:45 | build your bet on `team-data/cube.csv` |
| **13:45** | **merge checkpoint**: the leader scores each team on Jul to Sep 2026 (built from `team-data/` only) and watches each 90-second demo |
| 13:45 to 14:10 | integrate the winners |
| **14:10** | **freeze**: no new features |
| 14:10 to 15:00 | rehearse; record a backup video |
| 15:00 | pitches |

## 9. If you are stuck
More than 10 minutes blocked: tell your captain, who tells the leader. A data problem you found helps all teams: tell the leader at once so it goes in `docs/12`.
