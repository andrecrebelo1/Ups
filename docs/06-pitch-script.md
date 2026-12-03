# 06 — Pitch: structure, script and Q&A prep

> **Update (after the UPS briefing):** the product is now **customer-level** (see [08-ups-requirements.md](08-ups-requirements.md) and [09-action-plan-4-groups.md](09-action-plan-4-groups.md)). The global "volume vs revenue per piece" framing below is superseded; the research and methods still apply.

> **Confirmed by the organizers: 3.5 minutes pitch + 3.5 minutes jury Q&A per team.** The table below is a 3-minute master — use the extra 30 s on the trust/data-honesty beat (and keep a 3:30 hard stop). Prepare the Q&A table as seriously as the pitch: it is half your airtime.
> Rule from the research: **a simple story the judges understand beats a clever one they don't.**

---

## One-line positioning (fill in after Q2)

> *"We turn weeks of manual volume-and-yield analysis into a 30-second answer — a forecast that tells Operations, Finance and Marketing **what will happen, why, and what to do**."*

**Hook (verify the numbers first!):** UPS's own Q3 2026 headline — *U.S. volume down ~3%, revenue per piece up ~6%*. **Which part of that RPP rise is real pricing, and which is just mix?** Our tool answers that automatically.

---

## 3-minute script

| Time | Slide / screen | What you say (keep it spoken, not read) |
|---|---|---|
| **0:00–0:25** | **1. Problem** | The hook above. "Today answering that takes analysts days across Ops, Finance and Marketing. By then the decision window has closed." |
| **0:25–0:45** | **2. Solution** | One line positioning + one diagram: *data → forecast → shifts → explanation → action*. |
| **0:45–2:00** | **Live demo** (one continuous flow) | 1) Forecast with band: "next 28 days, 80% interval." 2) Segments: "large accounts declining, SMB growing." 3) RPP Radar: flagged shift → waterfall "of the +X% RPP, Y is rate and Z is mix." 4) Click **Explain** → briefing with 3 actions (Ops / Finance / Marketing). 5) *(optional)* What-if slider. |
| **2:00–2:30** | **3. Why you can trust it** | "Every number is computed by code, never by the LLM — and a checker rejects any number it can't trace. Backtest vs baseline: WAPE X vs Y. We planted shifts in test data and recovered N of N." |
| **2:30–2:50** | **4. Impact + path** | "From days to seconds. Runs on their data; planners could ask it in Teams on Fabric/Foundry. Next: real-time feed, hierarchy reconciliation, their capacity rules." |
| **2:50–3:00** | **5. Close** | Repeat the one-liner. Ask: *"What data would you give us to pilot this?"* |

### Rules for the demo
- **One continuous flow**, no tab-hunting, no live typing of long text.
- Use **pre-loaded** selections; have a **cached LLM answer** as a fallback.
- Show **only what works.** Don't demo the shaky feature.
- Say **"synthetic data"** or **"sample data"** honestly in the first 20 seconds — then judges can't catch you on it.

---

## Slide list (5 slides is enough)

1. **The problem** — big number + the question.
2. **The solution** — diagram + one line.
3. *(Demo — not a slide)*
4. **Trust** — backtest table, bridge identity, grounding check. (One table, big font.)
5. **Impact & next steps** — before/after, path to production, the ask.

Design: one idea per slide, ≥28pt text, UPS-brown/gold used sparingly, no paragraphs.

---

## Likely jury questions — and strong answers

| Question | Answer |
|---|---|
| "How accurate is it?" | "On [data], 28-day WAPE is X% versus Y% for a seasonal-naive baseline, with rolling-origin backtests. Intervals cover ~80% as designed. On synthetic data the numbers prove the machinery, not UPS accuracy — we'd validate on your data first." |
| "Is it real-time?" | "The pipeline refreshes whenever a new day of data arrives; today it's simulated with batch updates. Production would plug into your feed — the forecast and explanation recompute in seconds." |
| "Why should we trust the explanations / hallucinations?" | "The LLM never calculates. A deterministic engine computes volume/mix/rate; the LLM only phrases verified facts, and a checker blocks numbers it can't trace. The bridge sums exactly to the total — it's tested." |
| "How is this different from our current forecasting?" | "Forecasting is table stakes. The new part is the automatic *why* — rate vs mix vs volume by segment — and the actions for each team." |
| "What does 'significant' mean?" | "A shift counts when it's statistically unusual **and** above a materiality threshold — adjustable. You'd set it per segment." |
| "What data would you need?" | "Daily pieces and revenue by segment and service at minimum; weight, surcharges and zone make the RPP explanation sharper; external signals (fuel, macro, weather) improve the forecast." |
| "Can it scale / what about hierarchies?" | "Yes — forecast at each level, then reconcile (MinT) so segments sum to the total. Models are zero-shot or lightweight, so thousands of series are feasible." |
| "What would you do next?" | "Validate on real data, add reconciliation, wire to a live feed, embed in Teams via Fabric/Foundry, and let planners tune capacity rules." |
| "What are the limitations?" | "Causes outside the data (e.g. a competitor's strike) show as 'unexplained'; we flag them instead of guessing. We don't claim causality, only attribution." |

---

## Pitch don'ts

- ❌ Reading slides · ❌ going over time · ❌ opening with your tech stack
- ❌ Quoting a UPS number you didn't verify · ❌ claiming real-time or causality you don't have
- ❌ Starting the deck in the last hour · ❌ a demo you haven't run 3× in a row

## Rehearsal checklist

- [ ] Run once **with the timer**, once **to a teammate who didn't build it**.
- [ ] Two people practice the **handoff** (who clicks, who speaks).
- [ ] Rehearse the **three hardest questions** above out loud.
- [ ] Record the backup video **after** the freeze, from the final build.
