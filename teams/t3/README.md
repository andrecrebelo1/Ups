# T3: Signals & product

**Your bet:** the signals UPS actually needs, and the clearest 90-second demo. Contract and rules: [../README.md](../README.md).

## Start
`python teams/t3/run.py data/cube.csv outputs/t3` works already. Open `prototype/index.html` to see the current demo (it has a 6-step guide).

## What UPS asked for (see docs/08)
Customers ranked in **pieces per day** (not percent), **service-level switches** (especially 1 to 3) with the **revenue effect**, and **signals** ("keep an eye on this customer").

## Ideas, in order of value
1. **Check the signals on the real data:** are the top growers/decliners plausible? Are the switchers real or noise? Show 2–3 real examples to UPS and ask "is this what you meant?"
2. **Materiality:** what size in pieces per day deserves a signal? Ask UPS (docs/10, question 2) and make it a visible threshold.
3. **Watchlist quality:** one clear reason per customer, no duplicates, sorted by impact.
4. **Department briefs:** each must pass the number check (`explain.verify_numbers`).
5. **The demo:** one sentence for the idea, 90 seconds, no clicking around. Build a Dash version only if the HTML prototype can't be reused.

## Done when
UPS's contact recognises your signals, and a stranger can say the idea in one sentence after 30 seconds of your demo.
