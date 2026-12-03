# Front-end prototype (clickable)

A self-contained page that shows what the final product could look like. **All numbers come from the tested engine in `starter/`
on SIMULATED data** (not UPS data). The briefing is a deterministic template, checked by `explain.verify_numbers`; an LLM replaces it later.

| File | What |
|---|---|
| `build_data.py` | Runs the engine (forecast, backtest, Shapley bridge, change-points, template briefing) -> `data.json` |
| `template.html` | The UI (plain HTML/CSS/JS + inline SVG charts, no dependencies, light and dark) |
| `assemble.py` | Injects the data -> `index.html` (open directly in a browser) and `artifact.html` (published fragment) |

```bash
python -I prototype/build_data.py && python -I prototype/assemble.py   # regenerate
# then open prototype/index.html
```

Screens: **Why engine** (headline, price/mix bridge, who moved it, verified briefing, 3 actions) · **Forecast** (28-day band, segment growth/decline,
backtest vs naive) · **RPP radar** (flagged shifts with a live threshold slider and planted-event score) · **Digest** (Monday message preview).
The scenario control ("largest account cuts X%") re-runs everything.

Honest limits: the scenario is a simulated change on the forecast, RPP is held at the last four weeks' level, the radar default threshold
was chosen on the same simulated data, and the digest is a preview (not wired to Teams/email).
The real app (Streamlit) should call the same `starter/` functions; this page is the design target.
