# team-data/: the clean REAL data for all three teams

**REAL UPS data, pseudonymised, cleaned once for everyone.** UPS confirmed it may be used and shared with the team. This repo is **private**; keep it that way. Do not copy these files anywhere outside the team.

Read first: [../CLAUDE.md](../CLAUDE.md) and [../docs/12-clean-data.md](../docs/12-clean-data.md).

| File | Content |
|---|---|
| `cube.csv` | `month, customer, service_level, pieces, revenue`. The contract file (1,000 individual customers `C-0001..` plus `OTHER`) |
| `cube_codes.csv` | same with raw service code `SL01..SL21` |
| `totals_monthly.csv` | all accounts per month (pieces, revenue, accounts, new-format columns) |
| `calendar.csv` | working days per month, including 2027 |
| `cleaning_report.txt` | each cleaning rule and its effect |
| `PACK.json` | history window and sha256 of every file |

**History stops at 2026-06 on purpose**: it is the training window for the bake-off. The full data (to 2026-09) is also in git under `../data/clean/`, so the scoring is an **honour system**: build your forecast from this folder only.

Check your copy is intact: compare the sha256 in `PACK.json`.
```bash
python -c "import hashlib,json;p=json.load(open('team-data/PACK.json'))['files'];print({n:hashlib.sha256(open('team-data/'+n,'rb').read()).hexdigest()==v['sha256'] for n,v in p.items()})"
```

Never in git: `customer_map.csv` (key to real account names).

Rebuilt by the leader with `python starter/make_team_pack.py`.
