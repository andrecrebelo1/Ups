# UPS challenge: Customer Volume Watchtower

**START HERE (10 minutes).** You do not need Git or Claude Code to follow this page.

> **Data & AI Summit, Thu 3 Dec 2026.** Code freeze **14:10**. Pitches from **15:00**: **3.5 min pitch + 3.5 min Q&A**. Awards 16:30.
> **Rule of the day: say on every number whether it is SIMULATED or REAL.**

## 1. The challenge
UPS wants a **2027 volume forecast per customer and per service level (1/2/3)**, showing:
- **who grows and who declines, in ABSOLUTE pieces per day** (a +400% on a tiny customer is a trap),
- **who switches service level, and what it does to revenue** (and RPP shifts),
- a **monthly forecast-vs-actual loop** with signals,
- views for **Operations, Engineering, Finance, Marketing**, in a dashboard.

Our product idea: the **Customer Watchtower**. Details: `docs/08-ups-requirements.md`, `docs/10`.

**We are one team.** The leader says who works on what (forecast, signals, dashboard, story).

## 2. The data: ONE file
**`data/cube.csv`**: the single cleaned data file. REAL UPS data, pseudonymised, cleaned once for everybody (UPS allowed sharing it with the team). **Do not share it outside the team.**

| Column | Meaning |
|---|---|
| `month` | `YYYY-MM-01`, from 2024-01 to 2026-09 |
| `customer` | `C-0001..` (1,000 biggest accounts) or `OTHER` (all the rest together) |
| `service_level` | 1, 2 or 3 (**proxy**: see below) |
| `pieces` | packages that month |
| `revenue` | RPP x pieces (currency unconfirmed) |

Do **not** use `data/raw.xlsx` (the untouched UPS file; only for rebuilding). Do **not** clean anything yourself.

## 3. Run it (Windows PowerShell or any terminal)
Unzip the team kit (or clone the repo, see `docs/13`), open a terminal **inside the folder**, then:
```bash
pip install -r requirements.txt                 # numpy + pandas + pytest
python -m pytest -q starter                     # optional: all tests pass
python starter/run_all.py                       # reads data/cube.csv, writes outputs/forecast.csv, accuracy.csv, signals.json
```
Python 3.10 or newer (`py --version` on Windows). Dashboard people also: `pip install -r requirements-app.txt`.

## 4. What you must know about the data (changes what you may claim)
1. **Revenue = rate x pieces.** The currency is unconfirmed: say "currency units".
2. **Service levels are a PROXY.** UPS has not told us which of `SL01..SL21` is level 1, 2 or 3; we grouped by price. The sign of the switching effect flips with the mapping. Write **"proxy levels"** on every screen and slide.
3. **`OTHER` is a residual bucket, not a customer.** Never rank it or call it a grower.
4. **Use pieces per day**, not per month; scale with `(days_target / days_last_year) ** 0.78` (2027 working days in `docs/12`).
5. **Do not call the rate rise a "price increase"** (Jan to Sep 2026: pieces -1.7%, revenue +10.8%, revenue per piece +12.8%). UPS has not said what the new Dec 2025 file format includes.
6. **Accuracy reality:** total pieces 3.6 to 5% (same month last year x working-day ratio), per customer 30 to 46%. UPS's "3 to 5%" is a **total-level** human figure. **Never compare our per-customer error with it.** The shared engine loses to "same month last year" at total level: beat that, or say you did not.
7. **Attribution is accounting, not causality**: say "associated with".
8. **Never show or guess real account names.** Customers are `C-0001..`.

Everything in detail: `CLAUDE.md` (the full brief) and `docs/12-clean-data.md`.

## 5. Test your forecast without fooling yourself
```bash
python starter/holdout.py make data/cube.csv --months 3 --out-dir outputs/selftest
python teams/_template/run.py outputs/selftest/train_cube.csv outputs/self
python starter/holdout.py score outputs/self/forecast.csv --holdout outputs/selftest/holdout_secret.csv --train outputs/selftest/train_cube.csv
```
Copy `teams/_template/` to `work/<yourname>/` and improve your copy. Do not edit `starter/`.

## 6. Timeline (local time)
| When | What |
|---|---|
| now to **14:10** | build; the leader merges good work as it arrives |
| **14:10** | **FREEZE**: no new features |
| 14:10 to 15:00 | rehearse, record a backup video |
| 15:00 | pitches (3.5 + 3.5 min) |

Stuck more than 10 minutes: tell the leader. A data problem you found helps everyone: tell the leader at once.

## 7. Connect your Claude, upload your work
**[docs/13-connect-claude-and-upload.md](docs/13-connect-claude-and-upload.md)**: accept the GitHub invite, `git clone -b claude/gracious-cannon-6tw8np https://github.com/andrecrebelo1/Ups.git`, `cd Ups`, run `claude`, push only your own folder to your own branch `work-<yourname>`. No Git? Zip your folder and post it in the group chat. **Never** add raw files, screenshots, transcripts or decks to the repo.

| Path | What |
|---|---|
| `data/cube.csv` | the one cleaned data file |
| `CLAUDE.md` | the full brief (read automatically if you use Claude Code in this folder) |
| `STATUS.md` | what is done and open |
| `docs/` | `08` UPS requirements, `10` product idea, `12` the clean data, `13` connect and upload |
| `starter/` | the tested shared engine (numpy + pandas) |
| `prototype/` | clickable design target (built on SIMULATED data): open `prototype/index.html` |
| `outputs/` | your generated results (local only) |

## 8. Honest caveats
- The prototype and the engine's first results were built on **simulated** customers; they show the method, not UPS accuracy. The real-data numbers are in `docs/12-clean-data.md`.
- Per-customer forecast error is several times the total error. Report both.
- Optional installs (`dash`, `plotly`, `lightgbm`, Chronos-2) are untested here: smoke-test early.
