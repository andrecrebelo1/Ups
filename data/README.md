# data/ (REAL UPS data, pseudonymised, private repo)

UPS confirmed the data may be used and shared with the team. This repo is **private**: keep it that way, never copy these files elsewhere.

| Path | What |
|---|---|
| `raw.xlsx` | the UPS Excel file as received (sheets 2024, 2025, 2026). Never edit it |
| `clean/` | the full cleaned files to 2026-09: `cube.csv`, `cube_codes.csv`, `totals_monthly.csv`, `calendar.csv`, `cleaning_report.txt`, `manifest.json` |

Not in git: `data.csv` (142 MB, above GitHub's 100 MB limit): `python starter/xlsx_to_csv.py data/raw.xlsx` rebuilds it. `customer_map.csv` (private key), `train_cube.csv`, `holdout_secret.csv`.

**Bake-off rule (honour system):** build your forecast from `team-data/cube.csv` (history to 2026-06). Jul to Sep 2026 is the scored window.

Rebuild everything from the raw file:
```bash
python starter/xlsx_to_csv.py data/raw.xlsx
python starter/clean_data.py data/data.csv
python starter/calendar_days.py data/data.csv
```
The sha256 values in `clean/manifest.json` must match. Details: [../docs/12-clean-data.md](../docs/12-clean-data.md). Fake data for tests: `python starter/synth_customers.py` (SIMULATED).
