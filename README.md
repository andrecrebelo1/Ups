# UPS challenge: Customer Volume Watchtower

> **New here? Start with [GETTING-STARTED.md](GETTING-STARTED.md)** (5 minutes), then [docs/08-ups-requirements.md](docs/08-ups-requirements.md) (what UPS asked for) and [docs/09-action-plan-4-groups.md](docs/09-action-plan-4-groups.md) (who does what). Git help: [GIT-CHEATSHEET.md](GIT-CHEATSHEET.md). Team: [TEAM.md](TEAM.md). Live status: [STATUS.md](STATUS.md).

**The challenge:** UPS wants a **2027 volume forecast per customer and service level (1/2/3)**, with **who is growing or declining in actual pieces**, **who is switching service level and what it costs in revenue**, a **monthly forecast-vs-actual loop with signals**, and views for **Operations, Engineering, Finance and Marketing**.

**Our product:** the *Customer Watchtower*: forecast, movers, switching, loop, department briefs, shown in a dashboard (Dash). Numbers come from code; an LLM may only phrase them, and a checker rejects any number it cannot trace.

**Real schedule:** prototype 13:00-15:00, **freeze at 14:10**, pitch **3.5 min + 3.5 min Q&A** from 15:00.

## Where things are

| Folder / file | What |
|---|---|
| `GETTING-STARTED.md`, `GIT-CHEATSHEET.md`, `TEAM.md` | Onboarding for the 8 students |
| `docs/` | Requirements (08), action plan (09), questions for UPS (10), research and methods (01-07) |
| `starter/` | The engine (numpy + pandas): simulated customers, forecast, signals, briefs, tests |
| `prototype/` | Clickable design target (open `prototype/index.html`) |
| `models/`, `insights/`, `app/`, `pitch/` | One folder per group, each with its own README |
| `data/`, `outputs/` | Local only (git-ignored): the cube and generated outputs |

## Try it
```bash
pip install -r requirements.txt
python starter/synth_customers.py          # simulated data -> data/cube.csv
python starter/run_all.py                  # forecast, accuracy, signals -> outputs/
python -I -m unittest discover -s starter -p 'test_*.py'     # 32 tests
```

## Rules
1. Only edit your own group's folder.
2. **No raw material and no real UPS data in the repo** (no transcripts, customer files, recordings or screenshots).
3. Say clearly whether numbers are **simulated or real**.
4. Freeze at 14:10.

## Honest caveats
- All results here are on **simulated** customers built with the stories the engine finds. They show the method works, not accuracy on UPS data.
- Per-customer forecast error is several times the total error. Report both.
- Optional installs (`dash`, `plotly`, `lightgbm`, Chronos-2) are untested here. UPS facts in `docs/02` came from search snippets and need confirming. The judging criteria are unknown.
