# data/ (git-ignored except this file)

Put the **cube** here, on your own machine only. **Nothing in this folder is uploaded to Git**, on purpose: real UPS data must not be in the repo.

Columns: `month` (YYYY-MM-01), `customer`, `service_level` (1|2|3), `pieces`, `revenue`

- Fake data: `python starter/synth_customers.py` writes `data/cube.csv`.
- Real data: save UPS's file here and run `python starter/run_all.py data/your_file.csv`.
