# T1 Statistics: your Claude's brief

Read `../../CLAUDE.md` first (project, data, hard rules, contract). This file is only what is specific to **T1**.

## Your bet
The **best classical forecast**, explainable in **one sentence**, with honest ranges. You win if you have the lowest **per-customer WAPE on existing customers** on the hidden months, and you do not lose at total level.

## Your files
Edit only `teams/t1/`. Start: `python teams/t1/run.py team-data/cube.csv outputs/t1` (works, it is the shared baseline). Copy modules from `starter/` into `teams/t1/` before you change them. Keep the contract outputs identical.

## Self-test (the official months are Jul to Sep 2026: do not use them for your model; make your own hold-out)
```bash
python starter/holdout.py make team-data/cube.csv --months 3 --out-dir outputs/selftest       # hides Apr to Jun 2026 for YOUR test only
python teams/t1/run.py outputs/selftest/train_cube.csv outputs/t1_self
python starter/holdout.py score outputs/t1_self/forecast.csv --holdout outputs/selftest/holdout_secret.csv --train outputs/selftest/train_cube.csv
```
Never use `--out-dir data`: that is the leader's folder for the official scoring. The official test is Jul to Sep 2026: your model must not have seen it.

## The bar (REAL data)
- Shared baseline self-test: total WAPE about 6.8%, per customer about 32%. Total-level: **same month last year x (working days ratio)^0.78 gets 3.6 to 5%**. Beat this at total level, or say you did not.
- Per customer, nobody will get below about 30% (top 10 about 19%). A method that looks great per customer is probably leaking.

## Highest-value ideas, in order
1. **Total level first:** seasonal naive on **pieces per day** (`calendar.csv`), then allocate to customers by recent share. This is the recommended structure; the shared engine does it the other way round and loses (8.9% vs 6.5% on full data).
2. **Fix the known baseline weaknesses** (they are free points):
   - the growth clip `np.clip(..., 0.4, 2.0)` in `customer_forecast.py`: a customer that collapsed to 1% of its volume is still forecast at 40% of last year (example: `C-0048`);
   - `OTHER` must not be forecast as a customer: forecast it as `total - kept customers` from `totals_monthly.csv`;
   - Dec 2025 base: use `pieces - pieces_new_format`.
3. Shrinkage: long tail towards the network seasonal shape, top customers individual.
4. **Revenue:** pieces x recent rate per (customer, level). Cells with under 100 pieces in the last 3 months must use the level's network rate (already in the baseline: `MIN_PRICE_PIECES`).
5. **Ranges:** indicative, at total level; per account intervals must be wide (error is 30 to 46%).

## Do not
Do not train on Jul to Sep 2026 (they are in `data/clean/`, but the bake-off is an honour system), do not claim per-customer accuracy near UPS's "3 to 5%" (that is total level), do not forecast new customers.

## Done when
Lower per-customer WAPE than the baseline on your self-test, no worse at total level, method explained in one sentence, tests added for what you change, and `run.py` still passes the contract.
