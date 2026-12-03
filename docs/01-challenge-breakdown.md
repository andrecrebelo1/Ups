# 01 — What the challenge is really asking

> **Update (after the UPS briefing):** the product is now **customer-level** (see [08-ups-requirements.md](08-ups-requirements.md) and [09-action-plan-4-groups.md](09-action-plan-4-groups.md)). The global "volume vs revenue per piece" framing below is superseded; the research and methods still apply.

## The one-sentence version

UPS analysts currently **spend days manually answering "why did volume or revenue-per-piece move?"**. They want an AI system that **forecasts volume, spots shifts, and writes the explanation itself** — so Operations, Finance and Marketing can act faster.

**Key takeaway:** the forecast is the easy half. The *automatic explanation* is what UPS says it lacks, so that is where you win or lose.

---

## Decomposing the brief

The challenge text contains six verbs. Each is a requirement the jury will look for.

| # | They say | What it means in practice | What the jury must *see* in the demo |
|---|---|---|---|
| 1 | "predict future volumes" | Forecast with **prediction intervals**, not one number, at a useful granularity (national → segment) | A forecast chart with an uncertainty band and a backtest score |
| 2 | "identify seasonality and trend shifts" | Separate seasonal pattern from real **structural breaks** (e.g. a customer glide-down) | A decomposition view + flagged change dates |
| 3 | "highlight growth or decline across customer segments" | Segment-level view with **who is growing, who is shrinking, and how much it matters** | A ranked segment table / chart |
| 4 | "detect significant RPP shifts" | Define "significant" (statistical + materiality), then alert | An RPP timeline with flagged shifts |
| 5 | "automatically explain the underlying factors" | Split every change into **volume vs mix vs rate**, rank causes, write it in plain language | A generated paragraph that cites numbers from the data |
| 6 | "clear, actionable recommendations … optimize capacity and strategic decisions" | Recommendations tied to a team (Ops / Finance / Marketing) and to a number | 3 concrete actions, each with an owner and a trigger |

Also in the text: **"historical and real-time shipment data"**. You will not have a real feed. Show a *refresh path* (new day of data in → forecast and explanation update), and be honest that it is simulated.

---

## Who the users are

- **Operations** — needs volume by day/week to size capacity (drivers, sort shifts, buildings).
- **Finance** — needs revenue = volume × RPP, and needs to know whether growth is *price* or *mix*.
- **Marketing / Sales** — needs to know which customer segments are growing or leaving.

The jury will probably include UPS people from these functions. Speak their language: *capacity, yield, revenue quality, customer mix*.

---

## Key definitions (confirm them with UPS — question 1)

- **ADV** — average daily volume (pieces per operating day).
- **RPP** — revenue per piece = revenue ÷ pieces. It moves for three different reasons:
  - **Rate:** the same product costs more (base-rate increase, fuel surcharge, accessorials, weight).
  - **Mix:** the customer or product mix shifts (more Ground Saver = lower RPP; more SMB or healthcare = higher RPP).
  - **Volume** has no effect on RPP itself — but it changes revenue.
- A *volume down, RPP up* quarter is a mix-and-rate story, not a demand-collapse story. See `docs/02` for what UPS actually reported.

---

## What the challenge is NOT

- Not a **model-accuracy contest**. A 0.5-point WAPE gain will not impress a jury that cannot verify it.
- Not a **dashboard of charts**. Charts that do not end in a decision are what "extensive manual analysis" already looks like.
- Not a **chatbot over a CSV**. Free-text LLM math is exactly how you lose trust.

---

## Success criteria you can defend

1. **Forecast is credible**: rolling-origin backtest, beats a seasonal-naive baseline, has calibrated intervals.
2. **Explanations are correct**: the volume/mix/rate bridge sums exactly to the total change (a test, not a claim).
3. **Detection is honest**: on data with *planted* shifts, show you recover them with few false alarms.
4. **Output is actionable**: every explanation ends in an owner + action + trigger.
5. **It is fast**: "from a week of manual analysis to 30 seconds". Ask UPS for the real "before" number.

---

## Biggest unknowns going in

| Unknown | Why it matters | Mitigation |
|---|---|---|
| Will UPS provide data at all? | Determines whether you model real or synthetic data | Question 1; the starter kit has a synthetic generator |
| What is "significant"? | Drives alerting thresholds | Ask, then make the threshold a visible slider |
| Time horizon & granularity | Daily building-level ≠ monthly national | Question 2 |
| Team size / skills | Decides the work split | Settle in minute 0 |
| Pitch length | Decides the script | Ask organizers on arrival |
