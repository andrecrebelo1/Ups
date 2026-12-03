# Group C: Dashboard (Dash)  (`app/`)

**Mission:** a link that opens in a browser tab, readable on a projector, that shows the five screens below. Design target: open `prototype/index.html`.

## You read only these files (never the raw UPS file)
- `data/cube.csv`, `outputs/forecast.csv`, `outputs/signals.json`, `outputs/accuracy.csv`
Create them with `python starter/run_all.py`.

## Screens
1. **Departments:** one card each for Operations, Engineering, Finance, Marketing
2. **Customers:** growers and decliners in **pieces per day** (sortable; show the % trap)
3. **Service levels:** share of levels 1/2/3 over time and who is switching, with revenue effect
4. **Forecast 2027:** total with range, drill down to one customer by service level
5. **Forecast vs actual:** monthly loop and the watchlist

## Setup
```bash
pip install -r requirements-app.txt     # dash + plotly (not tested in this repo; smoke-test early)
python app/app.py                       # you create this file
```

## Tips
- Keep it **one file at first**, then split. Commit after every working screen.
- **Anonymise customer names** on screen.
- Record a **backup screen video** after the freeze (kept on your laptop, not in Git).
- If Dash fights you, the prototype HTML is the fallback for the demo.
