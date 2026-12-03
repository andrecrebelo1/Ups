# 12 — The clean data: ONE version for every sub-team

> **REAL data** (UPS file, pseudonymised, UPS confirmed it may be used and shared with the team). Built by `starter/clean_data.py`, checked by independent re-computation from the raw file.
> **Team copy in git:** `team-data/` (private repo), history **cut at 2026-06** so the last 3 months stay hidden for the blind bake-off. The full files (to 2026-09) are in `data/clean/` and the raw Excel in `data/raw.xlsx` (both in git, private repo; `data/data.csv` is too big for GitHub, rebuild it with `xlsx_to_csv.py`). `customer_map.csv` is NOT in git; the code that makes them is here, so anyone with the raw file can rebuild byte-identical copies.
> Nothing below is simulated. **What is our assumption** is marked **PROXY** or **INFERENCE**.

## 1. Use it in 30 seconds

Put the four shared files in `data/` (or `data/clean/`) and work from them. Do not re-clean the raw file yourself: eight different cleanings means eight different numbers on stage.

| File | Rows | Use it for |
|---|---|---|
| `cube.csv` | month, customer, service_level (1/2/3), pieces, revenue | **The contract file.** Copy to `data/cube.csv`; `python starter/run_all.py` reads it |
| `cube_codes.csv` | month, customer, service_code (SL01..SL21), pieces, revenue | Same customers with the raw service codes. Use it when UPS gives the real level mapping |
| `totals_monthly.csv` | month, pieces, revenue, accounts, pieces_new_format, revenue_new_format, mixed_format | **All accounts**, not only the kept ones. Use it for total-level forecasts |
| `calendar.csv` | month, days_observed, days_rule, source | Working days per month (see section 5). Use it for pieces per day |
| `cleaning_report.txt`, `manifest.json` | | Every rule with its effect, checksums of the files |

Never share `customer_map.csv` (the key from `C-0001` to the real account names). It stays with the leader.

**Rebuild it yourself** (needs the raw Excel file and numpy + pandas):
```bash
python starter/xlsx_to_csv.py "Data Summit challenge data.xlsx"      # -> data/data.csv (all year sheets)
python starter/clean_data.py data/data.csv                           # -> data/clean/*
python starter/calendar_days.py data/data.csv                        # -> data/clean/calendar.csv
cp data/clean/cube.csv data/cube.csv
```
Compare `sha256` in `manifest.json` with the leader's: they must be identical.

## 2. What the raw file is

- **Monthly** data, **2024-01 to 2026-10**, 1.2 million rows, about **125,000 accounts** (pseudonymised), 21 service codes `SL01`..`SL21`.
- **Revenue = `RPP ¥` x `Package Quantity`** per row. `RPP ¥` is a *rate per piece*. Proof: from Dec 2025 the column `Distance` holds exactly RPP x quantity on 100% of its rows. The currency is not confirmed: say "currency units", not "$".
- `ADV` = quantity divided by a per-month day count (section 5).
- UPS told us to ignore `Cd`, `Package Actual Weight`, `Package Billed Weight`, `OC CD`, `Distance` (constants). We use `Distance` only as a marker of the new file format (section 4, rule on Dec 2025).

## 3. The cleaning rules (each is logged with its effect)

| # | Rule | Effect on the real file |
|---|---|---|
| R1 | **Drop the last month (2026-10)**: it is partial | 18,670 rows against about 36,000 in a normal month (about 19% of a month). Data therefore ends **2026-09** |
| R2 | **Cap quantity spikes** to the local median of the same account (±6 months) | **1 row** of 227 candidates: Nov 2024, about 501,000 pieces (8.8% of that month) against a normal 25-65k for that account |
| R3 | **Revenue = rate x quantity as given.** Only a billing *reversal* (rate < -5,000 and revenue < -1M) is set to 0 | **1 row**: a May 2025 credit that cancels the Nov 2024 spike in revenue only. Kept as given: 1,915 zero rates, 1,948 other negative rates (real adjustments), 874 rates above 5,000 (real special charges, about 1% of revenue) |
| R4 | **Sum duplicate** (account, service code, month) rows | 10,536 rows merged. Totals unchanged |
| R5 | **Credits stay netted.** In `cube.csv` a negative level cell is moved into the same customer's other levels (customer-month total kept); a customer-month with a zero/negative total is removed | 167 level cells; 39 customer-months removed (0.03% of pieces). **`cube.csv` is larger than `cube_codes.csv` by exactly that amount** |
| R6 | **1,000 individual customers**: top 1,000 by total pieces, plus top 500 of the last 12 months. Everyone else is `OTHER` | Kept accounts hold **90% of pieces and 79% of revenue**. 123,541 accounts are in `OTHER`. IDs `C-0001`.. rank by total pieces |
| R7 | **Service codes to levels 1/2/3 (PROXY)** | See section 4 |

Checks that ran: pieces and revenue are conserved from raw to every output (`CHECK ... PASS` in the report); an independent re-computation from the raw file reproduced `totals_monthly` and `cube_codes` exactly; no raw account name appears in any shared file; the output is byte-identical on every rebuild.

## 4. Things every team must know (these change what you may claim)

**1. Service levels are a PROXY.** UPS has not said how `SL01..SL21` map to levels 1/2/3. We grouped codes by price per piece (from the within-account price ladder): the full list is `PROXY_LEVEL_MAP` in `starter/clean_data.py` (**level 1** = SL01, SL03, SL04, SL09, SL15, SL16, SL19, SL20; **level 2** = SL05, SL08, SL10, SL14, SL17, SL21; **level 3** = SL02, SL06, SL07, SL11, SL12, SL13, SL18). Level 3 holds about 68% of pieces, level 1 about 7%. The assumption "highest price = highest priority" is **ours**. How much the story depends on it:

| Mapping | Level shares 1 / 2 / 3 | Revenue effect of switching, Jan-Sep 2026 vs 2025 |
|---|---|---|
| Proxy (used) | 7.7 / 23.7 / 68.7% | -3.9M |
| SL10 alone as level 2 | 7.7 / 16.4 / 75.9% | -7.0M |
| SL21 and SL08 merged into level 1 | 14.9 / 16.4 / 68.7% | +3.7M |

The **sign of the "switching" effect flips with the mapping**, and mix is under 10% of the total revenue change. **Say "proxy levels" on every screen and slide.** Service switching is real at account level (about 5-12% of accounts) but small in aggregate (about 5% of volume moves between levels per year).

**2. December 2025 has two file formats.** It contains 10,392 extra "new-format" rows (817k pieces = 12.4% of the month, 15% of its revenue) on top of the normal 35k. From Jan 2026 **every** row is new-format. They are not exact duplicates (quantities match in only 6% of pairs). Our reading (INFERENCE): extra late-posted volume, kept and summed. **Their rate is higher than the old rows on the same account+service** (about 23.6 against 18.7). Until UPS explains it: for a Dec-based seasonal forecast use the old-only base, `pieces - pieces_new_format` in `totals_monthly.csv` (that overstates Dec 2026 and 2027 by about 14% otherwise), or run both and show the difference.

**3. `OTHER` is a residual bucket, not a customer.** It is 8-12% of pieces but about 20% of revenue (new, small, high-rate accounts, selected by exclusion). Do not rank it among customers, do not forecast it as one series. For total-level forecasts use `totals_monthly.csv`; `OTHER` = total minus the kept customers.

**4. Revenue and rates.** The weighted average rate rose from about 17.8 (Jan-Sep 2025) to 20.0 (Jan-Sep 2026) (+12.8%); like-for-like on the same account and service it is +9.9%. The step started in Oct 2025 for SL10 and SL20, **before** the format change, but the new-format rates are higher in Dec 2025, so **do not call it a "price increase" until UPS confirms** what the new format includes (surcharges? fuel?). Revenue is also noisier than pieces: expect about 10% error at 12 months ahead even at total level.

**5. Per-account accuracy is poor, total accuracy is good.** Backtests on the real data (12-month rolling backtest):

| Level | Realistic error | Note |
|---|---|---|
| Total pieces | about **3.6-5%** | Last year's same month x (working days ratio)^0.78; plain last-year-same-month is 5-6% |
| Top 10 accounts | about 19% | |
| Top 100 / top 1,000 / all | 33% / 40% / 46% | |
| Same groups as one sum | 9% / 15% / 8.5% | |

UPS's "3-5%" is almost certainly a total-level figure. Do not compare our per-customer error with it. **The current engine (`starter/customer_forecast.py`) was tuned on simulated data and loses to plain last-year-same-month on this real data** (total WAPE 8.9% against 6.5% after the first real-data fixes): do not claim it beats a naive baseline until it is retuned.

**6. Credits** are real: 267k pieces over 3,500 accounts (0.16% of pieces), kept netted.

## 5. Working days (use pieces per day, not pieces per month)

The `ADV` divisor is not the number of weekdays: it equals **5 x the number of Wednesdays in the month, minus public holidays** (each Monday-Friday week belongs to the month of its Wednesday; Dutch-style holidays). It reproduces **all 34 observed months**, and chosen on 2024-2025 only it predicted 2026 correctly 10 of 10 (with Dutch defaults). The holiday list was fitted to the data, so 2027 is a prediction:

| 2027 | Jan | Feb | Mar | Apr | May | Jun | Jul | Aug | Sep | Oct | Nov | Dec |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Days | 20 | 20 | 24 | 19 | 18 | 25 | 20 | 20 | 25 | 20 | 20 | 24 |
| Confidence | high | high | medium | medium | **lowest** | high | high | high | high | high | high | high |

May rests on Ascension and Whit Monday and on 5 May not being a day off (it would be 17 otherwise). Volume reacts less than one-for-one to the day count: the fitted elasticity is about 0.8, so scale with `(days_target / days_last_year) ** 0.78`, not a plain ratio.

## 6. Questions for UPS (the answers decide what we may claim)

1. Which of `SL01..SL21` are service levels 1, 2 and 3?
2. From Dec 2025 the file format changed. Does the new format include surcharges or fuel? Why are rates higher on the same account and service?
3. Is `RPP ¥` revenue per piece, so that revenue = RPP x pieces? In which currency?
4. Is your 3-5% forecast error at total volume, per customer, or both, and for which horizon?
5. Is `ADV` pieces divided by working days, and which holidays does your calendar use (May 2027 especially)?
