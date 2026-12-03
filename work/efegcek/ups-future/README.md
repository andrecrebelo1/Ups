# UPS Future

## Run it from this repo

Needs Node 22+. From the repo root:

```bash
cd work/efegcek/ups-future
npm install
npm run import -- ../../../data/cube.csv   # encrypts the team cube into vault/ (creates .env with the vault key)
npm start                                   # open http://localhost:4317
```

Optional: add `OPENAI_API_KEY=...` to `.env` for the Advanced engine. `npm test` runs the self-test on SIMULATED data.
The vault, `.env` and CSVs are git-ignored: never commit them. All figures in the app are REAL (from `data/cube.csv`) unless the self-test says SIMULATED.


A chat interface for monthly shipping data: pieces and revenue by customer and service level. It answers questions, explains what moved revenue, flags accounts at risk, benchmarks pricing and forecasts the coming months. All data stays in an encrypted vault on this machine.

```
npm install
npm run import -- export.csv   # seal your data into the vault (creates .env + vault)
npm start                      # http://localhost:4317
npm test                       # vault, privacy, import, routing, tools and forecast checks
```

No data yet? `npm run seed -- --force` seals **simulated** demo data (120 fictional accounts C-0001…C-0120 + OTHER, Jan 2024 – Sep 2026). Without `--force` the seed script refuses to overwrite an existing vault, because that vault may hold your real data (with `--force` the old one is kept as `volume.vault.bak`). `npm test` never touches the vault; it builds the same simulated data in memory.

## Radar v3 forecasting model (Sepehr)

The app forecasts with **Radar v3** when `vault/radar.vault` exists, otherwise with the built-in Holt-Winters ensemble.

```bash
npm run radar          # seal the committed model output (radar/outputs/*.csv) into vault/radar.vault, no Python needed
npm run radar:model    # or: re-run the Python model on ../../../data/cube.csv first (pip install numpy pandas lightgbm shap)
npm start              # the console prints "Forecast model: Radar v3"
```

- **Model** (`radar/radar_v3.py`): one global LightGBM (Huber loss, 25 features, SHAP reasons) across ~1,000 customers, forecasting each customer's pieces/day 1–3 months ahead; after that each customer's predicted level × network seasonality, to Dec 2027. Split by service level and priced at each customer's recent rate per piece.
- **Where it shows:** Home chart, Forecast view and chat forecasts (any customer / service level / total), customer profiles ("Radar outlook" with reasons) and the Risk view (predicted decliners and growers next 3 months, revenue at risk next quarter, accounts moving volume out of level 1).
- **Accuracy (rolling backtest):** network total 4.2% (same-month-last-year 6.8%), service-level totals 6.3% / 4.0% / 5.2%, per customer 23.3% (same-month-last-year 41%). The 80% bands come from these errors.
- **Not modelled per customer:** the OTHER long-tail bucket and brand-new customers. Totals add OTHER with Holt-Winters; the app says how much of each forecast that is.

## Engines
- **Standard** (default): offline rules. Answers instantly; nothing leaves the machine.
- **Advanced** (OpenAI, GPT-6.2 Sol by default): add `OPENAI_API_KEY=…` to `.env` and restart. The model can only call the analysis tools; it sees aggregated results, never raw rows. Real customer names are swapped for aliases like `CUST-007` before anything is sent (`PRIVACY_MODE=off` disables this); codes like `C-0001` are already anonymous. Requests use `store: false`, so OpenAI doesn't keep the conversation. If it errors, the app answers with Standard instead.
  - Optional: `OPENAI_MODEL` (e.g. `gpt-5.4-mini` for a cheaper model), `OPENAI_MODEL_LABEL` (name shown in the app), `OPENAI_REASONING_EFFORT` (`low` / `medium` / `high`; `off` for models without reasoning).

When a request is vague ("hi", "who are our best customers?"), names an account that isn't in the data (`C-9999`), or asks for something the data can't answer (regions, weights, daily detail, profit), the app asks a short clarifying question with suggested follow-ups instead of guessing.

## The vault
- `vault/volume.vault` holds the data, compressed and sealed with AES-256-GCM. The key comes from `VAULT_PASSPHRASE` in `.env` via scrypt. Any change to the file makes it refuse to open.
- The decrypted data only exists in server memory. The server binds to 127.0.0.1, rejects foreign Host and Origin headers, sends a strict CSP, and has no endpoint that returns raw rows.
- `vault/audit.log` records each query: engine, tools used, and timing. It does not record the question text.
- **Back up `.env`.** Without the passphrase the vault cannot be opened.

## Data format
Run `npm run import -- export.csv`, or use **Vault → Import CSV** in the app. One row per month × customer × service level; header names are matched loosely:

```
month,customer,service_level,pieces,revenue
2026-09-01,C-0001,1,1843,"$110,412.50"
2026-09,OTHER,3,52210,731940.00
```
- `month`: `2024-01-01` or `2024-01` (`MM/DD/YYYY` also works; days roll up to their month). At least 6 months; 24+ for full seasonal forecasts.
- `customer`: a name or code. A row named `OTHER` is the long-tail bucket and is kept out of rankings and peer benchmarks.
- `service_level` (optional): codes such as `1`, `2`, `3`. They show as "Level 1" etc. unless you name them in `.env`, e.g. `SERVICE_NAMES=1=Next Day Air,2=2nd Day Air,3=Ground`.
- `pieces`: whole pieces for that month.
- `revenue` (optional, strongly recommended): `$` and `,` are fine; credits can be negative or in parentheses and are kept as booked.

There is no cost data, so profit and margin aren't available.

## How the numbers work
- **Invoice weeks.** UPS invoices weekly, so a month with five invoice days books ~25% more than a month with four. The app detects the invoice weekday from the data, compares periods per invoice week (like-for-like YoY), and converts back with the calendar.
- **Forecasting.** An equal-weight ensemble of Holt-Winters (multiplicative seasonality, damped trend, grid-fit) and seasonal-naïve × YoY trend, computed per invoice week and then multiplied by the invoice weeks in each future month. Short histories borrow the portfolio's seasonal shape; accounts that stopped shipping are held at their run-rate. Every forecast has an 80% interval and a 6-month holdout backtest (MAPE).
- **Pricing benchmark.** Each account's revenue per piece is compared with accounts in the same size band (Top 10, 11–50, 51–200, 201+ by last-12-month revenue), on the account's own service mix. Gaps can also reflect weight, zone and surcharge mix, which the data doesn't include, so treat them as a review list.
