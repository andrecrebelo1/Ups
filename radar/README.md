# Pieces-at-Risk Radar (Sepehr's solution)

Forecasts the next 1–3 months for **each of ~1,000 customers** with one global LightGBM model, then ranks customers by pieces/day at risk or growing, with plain-language reasons (SHAP). Customer forecasts roll up to service level and network totals, so Finance, Ops and Sales use one model.

## Run
```
python radar/radar_v3.py data/clean/cube.csv team-data/calendar.csv radar/outputs
python radar/rpp_by_service_level.py data/raw.xlsx radar/outputs
```
Outputs: `forecast.csv` (month × customer × service level, pieces + revenue to Dec 2027), `radar.csv` (ranked movers + reasons + P10/P90 band), `switchers.csv` (customers leaving service level 1, revenue effect), `accuracy.csv` (rolling backtest), RPP tables.

## Model (v3)
- Target: log(actual pieces/day ÷ customer's recent 3-month pieces/day), horizons 1–3 months.
- 25 features: momentum, YoY trend, seasonality, working days, volatility, size, **price per piece vs last year, service-level-1 share shift, number of service levels, network-wide trend**, recent peaks/dips.
- LightGBM, Huber loss, 800 trees, size-weighted (matches WAPE); smearing correction estimated on training data only.
- Quantile models (P10/P90) for bands. `radar_v2.py` is the previous, smaller version.

## Accuracy (rolling backtest, trained only on data before each forecast month)
| Level | Error |
|---|---|
| Network total, next month (12 monthly origins) | **3.4%** (3.2% blended 75/25 with working-day baseline) |
| Network total, 1–3 months ahead | ~4–5% |
| Service level 1 / 2 / 3 totals | 6.3% / 4.0% / 5.2% |
| Each of top 50 customers | 19.6% |
| Each of all customers (WAPE) | 23.3% (same-month-last-year: 41%) |

Per-customer monthly error can't reach 3–5%: single customers swing 30%+ on one order or contract. The model's value is cutting that error by ~43% vs last year's numbers and saying *why*.

## RPP by service level (Jan–Sep 2026 vs 2025)
Total RPP +12.8% (17.77 → 20.03): **+2.40 rate, −0.14 mix**, so the increase is pricing, not mix. SL20: RPP +22%, volume −10% (possible price pushback); SL21 volume +16% (possible shift from SL20 — hypothesis to validate).

## Caveats
- Data is monthly only (no weekly backtest possible). Oct 2026 partial, excluded.
- SL codes are anonymised; 2027 is indicative (existing customers, network seasonality); new customers not predicted. Slight under-forecast bias (~−1–2%).
