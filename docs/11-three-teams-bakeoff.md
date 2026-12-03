# 11 — 9 people, 3 parallel teams, best-of merge

> **RETIRED (3 Dec): we are now ONE team, there are no sub-teams, no blind hold-out and no `team-data/` pack.** The data is one file, `data/cube.csv`. This page is kept only for history.

> Supersedes the 4-group split in [09](09-action-plan-4-groups.md) for team structure. The contract, the timeline anchors and the rules still apply.

## The idea

Each team (3 people) builds the **whole pipeline** (data → forecast → signals → dashboard → story), but each team makes a **different main bet**. At the merge checkpoint the leader picks the best part from each team. Because every team follows the **same file contract**, parts are swappable.

## Honest warning (read this)

Three teams doing everything means about **triple the work**, and merging is where this fails. Two rules prevent that:

1. **The forecast is decided by numbers**, not opinions (blind hold-out test below).
2. **The dashboard and the story are NOT blended.** The leader picks **one owner** for each, then takes at most 2–3 specific features from the others. A merged UI made of three styles is worse than any one of them.

## The three bets

| Team | Main bet | Success looks like |
|---|---|---|
| **T1 Statistics** | Best classical forecast: tune seasonality and shrinkage, top customers individually and the long tail grouped, honest ranges | Lowest customer-level error with a method you can explain in one sentence |
| **T2 ML** | A global model across all customers × levels (LightGBM, optionally Chronos-2; installs are untested, smoke-test early), features: lags, year-over-year ratio, month, customer size, level mix | Beats T1 on the same hold-out, or proves it does not |
| **T3 Signals & product** | The best signals (movers in pieces/day, service switches and revenue effect, watchlist, briefs) and the clearest demo flow, on the baseline forecast | UPS says "yes, this is what we meant", and the demo runs in 90 seconds |

Everyone still touches every part. You just spend most of your time on your bet. Start from the **working baseline**, not from scratch.

**Inside each team of 3:** one person on the **model/forecast**, one on **signals/insights**, one on the **dashboard and story**. Swap only if blocked.

## The contract (what makes parts swappable)

Every team provides **`teams/tN/run.py`** and the leader runs it the same way for all:

```bash
python teams/tN/run.py CUBE.csv OUT_DIR
```

It must write to `OUT_DIR`:

| File | Columns / keys |
|---|---|
| `forecast.csv` | `month, customer, service_level, pieces, revenue` (future months only) |
| `accuracy.csv` | `level, model_wape, naive_wape` |
| `signals.json` | `periods, movers{growers,decliners,pct_trap}, switchers, watchlist, bridge_totals, forecast_accuracy, correction_loop, facts, briefs, brief_check` (**add keys freely, never rename these**) |

The cube is `month (YYYY-MM-01), customer, service_level (1|2|3), pieces, revenue`.
Start: `teams/_template/run.py` already works (it calls the shared baseline).

## Folders and git

- **Each team edits only `teams/tN/`.** Never edit `starter/`: copy the module you want to change into your folder and change it there.
- `models/`, `insights/`, `app/`, `pitch/` hold the **final merged result**. Only the leader fills them at the merge.
- **The only data in git is `team-data/`** (private repo, pseudonymised real data, history cut before the hidden hold-out months). `data/raw.xlsx` and the full `data/clean/` are also in git now, so the hold-out is an **honour system** (forecast from `team-data/` only). `customer_map.csv` and `holdout_secret.csv` never go in git. `data/` and `outputs/` are git-ignored. The leader builds the pack with `python starter/make_team_pack.py`.

## The blind forecast test (decides the forecast)

The leader hides the last 3 months, teams forecast them, and everyone is scored the same way.

```bash
python starter/holdout.py make data/cube.csv --months 3     # leader: writes data/train_cube.csv and data/holdout_secret.csv
# give teams ONLY train_cube.csv. At the checkpoint the leader runs, per team:
python teams/t1/run.py data/train_cube.csv outputs/t1
python starter/holdout.py score outputs/t1/forecast.csv
```

Scores: **WAPE** at total, per customer and per customer × level, plus bias %, for all customers and for **existing customers** (nobody can predict new ones). **Primary metric: per-customer WAPE on existing customers.** A missing forecast counts as zero, so skipping hard customers does not help. Ties go to the simpler, more stable method.

## How each part is decided at the checkpoint

| Part | How | Who |
|---|---|---|
| **Forecast** | Hold-out numbers above | The numbers |
| **Signals** | Checklist: top growers/decliners right in pieces/day · switchers found with revenue effect · no silly alerts · does UPS's contact recognise them? | Leader, with UPS feedback |
| **Dashboard** | Dry run: opens, 6-step demo works, readable on a projector, no real names | Leader |
| **Story** | Can a stranger say the idea in one sentence after 30 seconds? | Leader |

**Merge rule:** the forecast comes from the winner by numbers. The dashboard and story come from **one** team. Specific signal rules or features from others are added by that owner, not blended.

## Timeline (anchored to the real schedule)

| When | What |
|---|---|
| **Now, first 20 min** | **Cube:** the leader plus one volunteer run `profile_data.py` then `to_cube.py`, then `holdout.py make`. Teams start immediately on the **simulated** cube (`python starter/synth_customers.py`) |
| **As soon as ready** | Share `cube.csv` and `train_cube.csv` by USB or drive. Teams switch to `train_cube.csv` for the forecast bake-off |
| **13:45 MERGE CHECKPOINT** | Leader runs the three `run.py` on `train_cube.csv`, scores them, and each team shows its 90-second demo |
| **13:45–14:10** | Integrate: winning forecast re-run on the **full** cube, chosen team's dashboard reads those outputs, story fixed |
| **14:10 FREEZE** | No new features |
| **14:10–15:00** | All 9 rehearse. Record a backup video of the demo |

If your clock is different, keep the order and shift the times.

## Team rules

1. **Pre-agree the rule: the numbers win.** No ego after the checkpoint.
2. Share useful discoveries across teams at once (for example a data problem), since everyone benefits.
3. Real customer names never on screen: the cube is anonymised.
4. Stuck for more than 10 minutes: tell your captain, who tells the leader.
5. Say clearly in the demo whether numbers are simulated or real.

## Risks

| Risk | Mitigation |
|---|---|
| Three teams all stuck on the same data problem | One shared cube, built once by the leader and a volunteer |
| Nobody finishes the dashboard | Start from `prototype/index.html`; it already works as a fallback demo |
| Merge chaos in the last 25 minutes | Fixed contract, one UI owner, freeze at 14:10 |
| Hold-out leaks (teams see the hidden months) | Give teams only `train_cube.csv`; keep `holdout_secret.csv` with the leader |
| T2's ML installs fail | T2 falls back to improving the statistical model; decide within 20 minutes |
