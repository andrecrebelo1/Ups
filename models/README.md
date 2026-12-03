# Group A: Data & Forecast  (`models/`)

**Mission:** turn UPS's file into the cube, forecast Nov 2026 to Dec 2027 per customer × service level, and measure the error honestly.

## You deliver
- `data/cube.csv` (git-ignored): `month` (YYYY-MM-01), `customer`, `service_level` (1|2|3), `pieces`, `revenue`
- `outputs/forecast.csv` (git-ignored): `month`, `customer`, `service_level`, `pieces`, `revenue`
- `outputs/accuracy.csv`: error **at total level AND at customer level** (they will differ a lot)

## Start here
```bash
python starter/synth_customers.py     # fake customers with planted stories
python starter/run_all.py             # baseline forecast + backtest + signals
```
Baseline method (`starter/customer_forecast.py`): forecast each **customer's total** as last year's same month × a shrunk year-over-year growth factor, then **split by the customer's recent service-level mix** (top-down; forecasting each level on its own extrapolated finished downgrades). **Your job is to beat it** (ML welcome: LightGBM global model with lags, month, customer size, service level; or Chronos-2). Compare on the same backtest. Keep whichever wins.

## Tips
- Forecast the **top customers individually** and group the long tail.
- Use **rolling-origin backtests** (not a random split). Report **WAPE** at customer level.
- Mark "existing customers only": new and churned customers are not predictable from history.
- If the real file is not here yet, use the synthetic cube with the same columns. Swap later with `python starter/run_all.py data/real_cube.csv`.
- **Never commit real data.**
