# T2 ML: your Claude's brief

Read `../../CLAUDE.md` first (project, data, hard rules, contract). This file is only what is specific to **T2**.

## Your bet
A **global ML model** across all customers x service levels (LightGBM, optionally Chronos-2). You win by beating T1 on the same hidden months, **or by proving honestly that ML does not help** (that is also a valid, useful result: say it with numbers).

## Your files
Edit only `teams/t2/`. Start: `python teams/t2/run.py team-data/cube.csv outputs/t2` (works, shared baseline). Keep the contract outputs identical. **Smoke-test `pip install lightgbm` in the first 10 minutes**; if it fails, switch to improving a statistical model with shrinkage and tell your captain. Installs are untested here.

## Self-test (the official months are Jul to Sep 2026: do not use them for your model; make your own hold-out)
```bash
python starter/holdout.py make team-data/cube.csv --months 3 --out-dir outputs/selftest       # hides Apr to Jun 2026 for YOUR test only
python teams/t2/run.py outputs/selftest/train_cube.csv outputs/t2_self
python starter/holdout.py score outputs/t2_self/forecast.csv --holdout outputs/selftest/holdout_secret.csv --train outputs/selftest/train_cube.csv
```
Never use `--out-dir data`. The official test is Jul to Sep 2026: your model must not have seen it (they are in `data/clean/`; do not use them).

## The facts that decide whether ML works here (REAL data)
- Only **30 months** of history (2024-01 to 2026-06). Seasonality has **at most 2 full cycles**. Many sparse series. ML overfits easily: **shrink toward the baseline**.
- The target must be **pieces per day** (use `calendar.csv`), otherwise the model learns the calendar, not the customers. Forecast the **customer total**, then split by recent level mix (more stable than per level).
- Strong baseline: same month last year x (working days ratio)^0.78 gets 3.6 to 5% at **total** level. A model that is not better than this at total level is not better.
- Per-customer error is 30 to 46% for everyone. Do not read a small per-customer gain as a breakthrough.
- Credits and spikes were already cleaned. `OTHER` is a residual bucket: exclude it from the training set as a "customer" and from the customer metric.
- Dec 2025 has extra new-format rows (higher rate, about 12% of that month's pieces): keep them out of seasonal features, or add a flag.

## Rules for your validation
- **Rolling-origin only, never a random split.** Features may use only data up to the forecast origin (lags 1, 2, 3, 12, year-on-year ratio of the last 6 months, month, size bucket, level mix and its trend).
- Compare with the baseline on the **same months**. Report per-customer **and** total WAPE and bias.
- Say clearly how many customers the model could not forecast (new or sparse).

## Done when
A better per-customer WAPE than the baseline on your self-test without being worse at total level, **or** a clear, honest finding that it does not help. `run.py` still passes the contract.
