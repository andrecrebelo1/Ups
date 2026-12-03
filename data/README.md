# data/ (REAL UPS data, pseudonymised, private repo)

UPS confirmed the data may be used and shared with the team. This repo is **private**: keep it that way, never copy these files elsewhere.

| File | What |
|---|---|
| **`cube.csv`** | **THE cleaned data file.** `month, customer, service_level, pieces, revenue`. 2024-01 to 2026-09. 1,000 customers `C-0001..` plus `OTHER`. sha256 starts `cf99956b54499f0a` |
| `raw.xlsx` | the UPS Excel file as received. **Only for rebuilding; do not analyse it** |

Not in git: `data.csv` (142 MB, above GitHub's 100 MB limit), `customer_map.csv` (private key to real names), the extra files the cleaner writes (`cube_codes.csv` with raw service codes, `totals_monthly.csv` for all accounts, `calendar.csv`, report, manifest).

Rebuild everything from the raw file (about 5 minutes; the sha256 in the manifest must match):
```bash
python starter/xlsx_to_csv.py data/raw.xlsx        # -> data/data.csv
python starter/clean_data.py data/data.csv         # -> data/clean/* (cube.csv is the one to use)
python starter/calendar_days.py data/data.csv      # -> data/clean/calendar.csv
```
Details: [../docs/12-clean-data.md](../docs/12-clean-data.md). Fake data for tests: `python starter/synth_customers.py` (SIMULATED; it overwrites `data/cube.csv`, so do not run it in your working copy of the real data).
