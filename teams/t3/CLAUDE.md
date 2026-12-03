# T3 Signals & product: your Claude's brief

Read `../../CLAUDE.md` first (project, data, hard rules, contract). This file is only what is specific to **T3**.

## Your bet
The **signals UPS actually needs** and the **clearest 90-second demo**, on top of the baseline forecast. You win if UPS's contact says "yes, this is what we meant" and a stranger can say the idea in one sentence after 30 seconds.

## Your files
Edit only `teams/t3/`. Start: `python teams/t3/run.py team-data/cube.csv outputs/t3` (works, shared baseline). Look at `prototype/index.html` (clickable design target, **built on SIMULATED data**; it is not yet rebuilt on the real data). `docs/08` says what UPS asked; `docs/10` is the product idea.

## What to deliver
1. **Signals on the REAL data** that survive a sanity check: top growers and decliners in **pieces per day** (not percent); service **switchers** with revenue effect; a **watchlist** with one clear reason per customer, sorted by impact; **department briefs** (Operations, Engineering, Finance, Marketing) that pass `explain.verify_numbers`.
2. **A materiality threshold** (what size in pieces/day deserves a signal) as a visible parameter, not a hidden constant.
3. **The demo:** one sentence for the idea, 90 seconds, no clicking around. Reuse the HTML prototype or Dash, whichever gets done; **the dashboard owner is picked by the leader at 13:45**.

## The facts that change what you may claim (REAL data)
- **Service levels are a PROXY** (UPS has not given the SL01..SL21 mapping). The sign of the switching revenue effect **flips with the mapping** (-3.9M, -7.0M or +3.7M depending on the assumption). Show it as "proxy levels, indicative"; never as a fact. Switching is real at account level (5 to 12% of accounts) but small in aggregate (about 5% of volume per year, under 10% of revenue change).
- **Revenue change is mostly rate, not volume:** Jan to Sep 2026 vs 2025 pieces -1.7%, revenue +10.8%, weighted rate +12.8% (like-for-like +9.9%). Do **not** call it a "price increase": UPS has not said what the new Dec 2025 file format includes. Say "revenue per piece rose".
- **Ten largest movers explain 77% of the net change.** That is the headline for Operations.
- **`OTHER` is not a customer.** The engine already excludes it from movers and the watchlist; keep it that way.
- The "percent trap" is real: a customer +9,762% is only 115 pieces/day. The engine ignores bases under 0.5 pieces/day (`MIN_BASE_PPD` in `starter/customer_analysis.py`).
- Attribution is **accounting, not causality**: "associated with".
- Customers are `C-0001..`. Never look up or guess real names. On screen show IDs only.
- Say on every screen and slide: **REAL data, proxy levels**. If you show simulated data anywhere, label it SIMULATED.

## Self-check before the 13:45 checkpoint
- Are the top 5 growers and decliners plausible when you look at their monthly series? (Plot a few.)
- Is each watchlist entry non-duplicated, with one reason and an impact?
- Does every number in a brief trace back to the data (`brief_check`: 0 ungrounded)?
- Can someone run your demo without you speaking over a loading screen?

## Done when
The signals are right on the real data, `signals.json` keeps its contract keys, tests are added for what you change, and your demo runs in 90 seconds.
