# T2: ML

**Your bet:** a global model across all customers × service levels that beats the statistical baseline. Contract and rules: [../README.md](../README.md).

## Start
`python teams/t2/run.py data/cube.csv outputs/t2` works already (shared baseline). Replace the forecast step with your model but keep the output files identical.

## Suggested approach
- **Target:** next-month pieces per customer × level (or per customer total, then split by recent level mix: it was more stable for service switchers).
- **Features:** lags 1, 2, 3 and 12, year-over-year ratio of the last 6 months, month of year, customer size bucket, service level, recent level mix and its trend.
- **Models:** LightGBM (global), optionally Chronos-2 zero-shot with covariates. **Installs are untested here: smoke-test in the first 10 minutes** (`pip install lightgbm`). If they fail, switch to improving the statistical model and tell your captain.
- **Validation:** rolling-origin only, never a random split. Compare with the baseline on the same months.

## Watch-outs
- About 34 months of history and many sparse series: ML can overfit. Shrink toward the baseline.
- Report the **per-customer** error, not just the total (the total always looks good).
- New and churned customers cannot be predicted: say so.

## Done when
A better per-customer WAPE than the baseline on the hold-out, or a clear, honest finding that it does not help.
