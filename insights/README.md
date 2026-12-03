# Group B: Signals & Insights  (`insights/`)

**Mission:** tell each department what matters, in **absolute pieces**, and what it is worth in revenue.

## You deliver `outputs/signals.json` (git-ignored) with
- **Movers:** customers ranked by change in **pieces per day** (growers and decliners), with % only as context, plus the "% trap" list (huge %, tiny volume)
- **Switchers:** customers moving between service levels 1/2/3, how many pieces moved, and the **revenue effect**
- **Revenue bridge:** customer volume + service switching + rate (adds up exactly)
- **Watchlist:** customers to keep an eye on, with a one-line reason each
- **Monthly adjust loop:** actual vs forecast → corrected next month
- **Department briefings** (Operations, Engineering, Finance, Marketing) that pass the number check (`starter/explain.verify_numbers`)

## Start here
`starter/customer_analysis.py` has the first versions (movers, switchers, bridge, watchlist). Read its docstring, run `python starter/run_all.py`, then improve the rules and wording.

## Tips
- Materiality rule: show a customer only if its change is large in **pieces per day** or in **share of the total change**. Ask UPS for their threshold (`docs/10`).
- Attribution is accounting, not causality: say "associated with".
- Every number in a briefing must come from code. The LLM (if used) only phrases it.
