# 09 — Action plan: 8 students, 4 groups, 1 leader

> **Update:** we are 9 people, so the structure is now **3 parallel teams** with a best-of merge: see [11-three-teams-bakeoff.md](11-three-teams-bakeoff.md). The data contract, timeline anchors and git rules below still apply.

> Assumes it is about **12:10 now**. Real schedule: lunch to 13:00, **prototype 13:00–15:00, freeze code at 14:10**, pitch from 15:00 (**3.5 min + 3.5 min Q&A**).
> **All requests go through the leader.** To keep the leader from becoming the bottleneck, each group has a **captain** who talks to the leader; people inside a group decide among themselves.

## The product (v2, one line)

**"Customer Watchtower":** a monthly forecast to Dec 2027 **per customer and service level (1/2/3)**, with **who is growing or declining in actual pieces**, **who is switching service level and what it costs in revenue**, a **forecast-vs-actual loop**, and **one view per department** (Operations, Engineering, Finance, Marketing).
Design target: the clickable prototype in `prototype/` (open `prototype/index.html`). Real app: **Dash**.

## Four groups of two

| Group | Mission | Owns (folder) | Delivers | Skills wanted |
|---|---|---|---|---|
| **A. Data & Forecast** | Turn UPS's file into the cube, forecast 2027, measure error | `data/`, `models/` | `outputs/forecast.csv`, `outputs/accuracy.csv` | ML / Python (the people with the ML background) |
| **B. Signals & Insights** | Movers in absolute pieces, service switching, revenue bridge, watchlist, monthly adjust loop, narratives | `insights/` | `outputs/signals.json`, department briefings | Analytics, SQL/pandas, a bit of writing |
| **C. Dashboard** | The Dash app with 5 screens, filters, a link that opens | `app/` | Running app + backup screen recording | **Montes + one more**, Python Dash/Plotly |
| **D. Business & Pitch** | UPS liaison, validation, value case, deck, script, Q&A, timing | `pitch/` | Deck, 3.5-minute script, Q&A sheet | Communication, business sense |

**Leader (you):** decisions, integration, UPS contact, merges, checkpoints. **Do not code** unless blocked.

## The contract between groups (so nobody waits)

Everything flows through three files. Until real data arrives, use the synthetic generator.

1. **`data/cube.csv`** (A produces) — one row per month × customer × service level:
   `month` (YYYY-MM-01), `customer`, `service_level` (1|2|3), `pieces`, `revenue`
2. **`outputs/forecast.csv`** (A produces) — `month`, `customer`, `service_level`, `pieces`, `revenue` (future months, to 2027-12)
3. **`outputs/signals.json`** (B produces) — movers, switchers, watchlist, revenue bridge, department briefs

The app (C) reads **only** these files. Starter code: `starter/synth_customers.py`, `starter/customer_forecast.py`, `starter/customer_analysis.py`.

## Timeline (anchored to the real schedule)

| When | Everyone | A: Data & Forecast | B: Signals | C: Dashboard | D: Pitch |
|---|---|---|---|---|---|
| **12:10–12:25** | Leader kicks off, reads `docs/08` | Ask UPS for the file / a 20-row sample | Read `docs/08`, list the signals | Open `prototype/index.html`, plan screens | Ask UPS the **top 3 questions** (`docs/10`) |
| **12:25–13:00** (lunch in shifts) | | Load data into `cube.csv` (or use synthetic); baseline forecast runs | Movers + switchers on the cube | Dash skeleton reading the 3 files (synthetic) | Storyline + department value table |
| **13:00 CHECKPOINT 1** | Leader: cube → forecast → one screen running end to end | | | | |
| **13:00–13:45** | | Backtest, 2027 forecast, customer-level error table | Watchlist, revenue bridge, adjust loop, department briefs | All 5 screens, filters | Deck draft, demo script |
| **13:45 CHECKPOINT 2** | Leader: full demo path once, decide what to cut | | | | |
| **13:45–14:10** | Fix, polish, **real data swap** | | | | |
| **14:10 FREEZE** | **No new features** | | | | |
| **14:10–15:00** | **Pitch prep** | Be ready to answer ML questions | Be ready to answer "how does it work" | **Record the backup video** | Two timed rehearsals |

**If the real data does not arrive by 13:00:** run everything on synthetic data, label it clearly, and show that the pipeline swaps to the real file in one step.

## Leader rules (so everything passes through you without jamming)

1. **One channel** (e.g. a WhatsApp group "Leaders") for captains; groups chat internally.
2. **Captains report at the two checkpoints (13:00, 13:45)** and when **blocked more than 10 minutes** or when scope changes.
3. **Scope changes need your approval.** The default answer to new ideas is "after the freeze".
4. **You own the demo path** (which screens, in what order) and the 3.5-minute story.
5. **You talk to UPS**; others pass questions to group D.

## Git (so nobody overwrites anyone)

Everything is explained step by step in [GETTING-STARTED.md](../GETTING-STARTED.md) and [GIT-CHEATSHEET.md](../GIT-CHEATSHEET.md).

- Each group edits **only its own folder** (table above). No two groups touch the same file.
- Daily loop: `git pull --rebase` → work → `git add -A && git commit -m "A: ..."` → `git pull --rebase && git push`. Never force-push.
- **No raw material and no real UPS data in the repo.** `data/` and `outputs/` are git-ignored on purpose; transcripts, recordings, screenshots and customer files stay on your own laptop.
- The leader decides when to merge into the final branch (suggest creating a `main` from the current branch).

## Definition of done per group

- **A:** `forecast.csv` for Nov 2026–Dec 2027; a table with **total error and customer-level error** (they differ a lot); a note on how small customers and new/churned customers are handled.
- **B:** top 10 growers and decliners **in pieces per day**; list of switchers with **revenue effect**; watchlist with a reason per customer; four department briefings that pass the number check.
- **C:** a link that opens, 5 screens, readable on the room's screen, dark text on light background, works without Wi-Fi.
- **D:** deck (≤5 slides), 3.5-minute script, answers to the 8 likely jury questions, a timed rehearsal ≤ 3:30.

## Pitch story (v2)

1. **Hook:** "Your total moves 4%, but behind it three customers move thousands of pieces a day, and some are quietly dropping from service level 1 to 3."
2. **Demo:** Departments view → the watchlist → one customer (forecast by level) → the switching revenue effect → the monthly forecast-vs-actual correction.
3. **Trust:** error at customer level (honest), number checker, simulated or real data stated up front.
4. **Value:** Operations plans staffing, Finance sees revenue and risk, Marketing gets named targets, Engineering gets the priority mix.
5. **Ask:** "Pilot on your top 20 customers."

## Risks and who watches them

| Risk | Owner | Mitigation |
|---|---|---|
| No real data in time | A + D | Synthetic with the same schema; swap script |
| Customer-level forecast is noisy | A | Top-N customers individually, long tail grouped; show intervals |
| Dashboard not ready | C | Prototype HTML as fallback; backup recording |
| Over-claiming accuracy | D + leader | Say "simulated" or "backtest on real data, N months" exactly |
| Leader bottleneck | Leader | Captains, scope rule, checkpoints |
