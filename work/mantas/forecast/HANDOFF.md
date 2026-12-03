# HANDOFF: monthly volume forecast (REAL data, pseudonymised)

## Run (Windows PowerShell)
```powershell
pip install numpy pandas lightgbm
python work/mantas/forecast/model.py data/cube.csv data/clean/calendar.csv outputs/forecast
```
Or from Python:
```python
import sys; sys.path.insert(0, "work/mantas/forecast")
from model import run_forecast
res = run_forecast("data/cube.csv", "data/clean/calendar.csv", "outputs/forecast")
fc, acc = res["forecast"], res["accuracy"]      # DataFrame, dict
top = fc[fc.customer != "OTHER"].groupby("customer").forecast.sum().nlargest(10)
print(f"Total WAPE {acc['baseline']['total_wape']:.1%} (backtest Jul-Sep 2026, REAL)")
```
It retrains on every call (~1 min). Saved LightGBM models: `outputs/forecast/lgbm_{mid,p10,p90}.txt` (`lightgbm.Booster(model_file=...)`).

## Input files
- `cube.csv`: `month (YYYY-MM-01), customer, service_level (1/2/3, PROXY levels), pieces, revenue`
- `calendar.csv`: `month (YYYY-MM), days_observed, days_rule` (working days, includes 2027)

## Outputs (`outputs/forecast/`)
**forecast.csv** has the next 3 months after the last data month, one row per customer × level:
| column | meaning |
|---|---|
| month | forecast month |
| customer, service_level | `C-0001..` or `OTHER` (a residual bucket, not a customer: never rank it); proxy level |
| forecast | pieces, from the model that won the backtest at total level (`model` column) |
| p10, p90 | LightGBM quantile band (80%). It is centred on the LightGBM forecast, not on the baseline |
| baseline, lightgbm | both models' pieces |
| expected_rpp | revenue per piece over the last 3 months (currency units) |
| expected_revenue | forecast × expected_rpp |

**backtest.csv**: trained up to 2026-06, forecast Jul-Sep 2026. Columns: `customer, service_level, target_month, actual, baseline, lightgbm, p10, p90`.
**accuracy.json**: WAPE at total / customer / customer × level for both models, total bias, winner, pass vs 4.2%.

## Accuracy (REAL, one backtest: train to 2026-06, forecast Jul-Sep 2026, no tuning)
| | Baseline | LightGBM |
|---|---|---|
| Total WAPE | **2.9%** | 16.2% (bias -16%) |
| Per customer | 38.3% | **26.3%** |
| Per customer × level | 42.4% | **28.7%** |

The approximate error per forecast is ±3% on the total (≈ ±150k pieces per month). On a single customer it is ±26–38% of that customer's volume.

## Model
- **Baseline:** same month last year × (working days / last year's working days)^0.78 × recent 6-month YoY growth, shrunk toward 1 for small series.
- **LightGBM:** one global model on log(pieces), predicting 1–3 months ahead directly from features known at the forecast origin (lags, rolling means, YoY, month, working days, level).

## Limitations
- One backtest window only (3 months). This is not a 12-month rolling test.
- LightGBM underpredicts the total. The log target biases big series down, mostly `OTHER`. Use LightGBM for per-customer ranking and the baseline for totals.
- Service levels are a PROXY. Revenue uses the last 3 months' rate. New customers cannot be predicted.
- Dec forecasts would use Dec 2025, which mixes two file formats (docs/12). The current horizon (Oct-Dec 2026) includes Dec 2026: treat it with care.
- There are no tests, no SHAP and no cold-start rule yet: these were cut for time.
