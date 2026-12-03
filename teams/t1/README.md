# T1: Statistics

**Your bet:** the best classical forecast, explained in one sentence. Contract and rules: [../README.md](../README.md).

## Start
`python teams/t1/run.py data/cube.csv outputs/t1` already works (shared baseline, top-down: customer total × recent service-level mix).

## Ideas, in order of value
1. **Check the data first** (gaps, partial last month, level mapping): a data problem beats any model.
2. **Tune the baseline:** growth window (6 months?), shrinkage strength, how to hold new customers, how long to trust the recent level mix.
3. **Top customers individually, long tail grouped:** fewer noisy series.
4. **Seasonality:** with about 2 years of history, borrow seasonality from the whole network (a shared monthly shape) for small customers.
5. **Honest ranges** at total level, and say they are indicative.

## Done when
Lower per-customer WAPE than the baseline on the hold-out, and you can explain the method in one sentence.
Compare with `python starter/holdout.py score` (the leader runs the official one).
