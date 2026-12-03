# Front-end prototype v2 (customer level, clickable)

Design target for the Dash app. **All numbers come from the tested engine in `starter/` on SIMULATED customers** (not UPS data). The briefings are templates, checked with the same number check an LLM would pass.

```bash
python -I prototype/build_data.py && python -I prototype/assemble.py     # regenerate
# then open prototype/index.html in a browser
```

| File | What |
|---|---|
| `build_data.py` | Runs the engine (`starter/run_all.compute`) and exports `data.json` |
| `template.html` | The UI: plain HTML/CSS/JS, inline SVG charts, light and dark, works on a phone |
| `assemble.py` | Writes `index.html` (open directly) and `artifact.html` (published fragment) |
| `v1/` | The first version (segment level, global headline). Kept for reference |

**Presenting it:** the page opens with the idea in one sentence, and a **demo guide** at the bottom walks through 6 steps (Departments, Forecast, Customers, Percent trap, Downgrades, Monthly loop). Use the **Next** button or the **arrow keys**; **Hide** removes the guide for free exploration.

**Screens:** Departments (Operations, Engineering, Finance, Marketing, with a "did it find what we planted" check) · Customers (growers and decliners in **pieces per day**, toggle to see the percent trap) · Service levels (share over time, switchers with revenue effect, what-if) · Forecast 2027 (total with range, one customer by level) · Forecast vs actual (monthly correction, error per customer, watchlist).

**Honest limits:** the what-if moves are assumptions; revenue is forecast at the last three months' prices; new customers are not predicted; the correction strength was tested on the same simulated data.
