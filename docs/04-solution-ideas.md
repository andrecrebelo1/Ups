# 04 — Solution ideas and recommended build

> **Update (after the UPS briefing):** the product is now **customer-level** (see [08-ups-requirements.md](08-ups-requirements.md) and [09-action-plan-4-groups.md](09-action-plan-4-groups.md)). The global "volume vs revenue per piece" framing below is superseded; the research and methods still apply.

## The three ideas

### Idea 1 — **Forecast + Explain Copilot** (driver-aware forecasting)
A hierarchical volume forecast (segment → total) with intervals, plus an auto-generated **"why did it move?" briefing**: trend, seasonality, shifts, and which segments drive the change.

- **Core pieces:** forecast model + backtest → decomposition → volume/mix/rate bridge → LLM narrative from verified facts.
- **Wow moment:** click "Explain" → a paragraph with real numbers appears in seconds.
- **Risk:** low. Most of it exists in `starter/`.

### Idea 2 — **RPP Radar** (revenue-quality monitor)
A watchtower on revenue per piece: flags significant RPP shifts per segment/service and ranks the cause — **rate vs mix** (and fuel/weight/service-level if the data has them).

- **Core pieces:** weekly RPP series → change-point detection with a materiality threshold → RPP bridge → alert card with the top cause.
- **Wow moment:** *"RPP +6% — but only +2.1 points is price; +3.9 points is just losing low-yield volume."*
- **Risk:** medium. Depends on how much RPP-driver data UPS gives (fuel, weight, zone).

### Idea 3 — **Capacity What-If Planner**
A scenario simulator over the forecast: sliders for *large-customer glide-down*, *peak surge*, *fuel-surcharge change* → new volume band → capacity gap (e.g. % of capacity used, pieces over/under) plus a recommended action.

- **Core pieces:** forecast re-run with changed inputs + a simple capacity rule (ask UPS for a rule of thumb, otherwise a labeled assumption).
- **Wow moment:** drag a slider, watch the forecast band and the recommendation change live.
- **Risk:** medium-high — capacity numbers are assumption-heavy; be explicit they are illustrative.

---

## Comparison

| | Idea 1 Forecast + Explain | Idea 2 RPP Radar | Idea 3 What-If Planner |
|---|---|---|---|
| Covers brief items | 1, 2, 3, 5 | 4, 5 | 1, 6 |
| Build effort | Medium | Medium | Medium-high |
| Demo impact | High | **Highest** (specific, surprising) | High (interactive) |
| Needs UPS-specific data | Low | **Medium-high** | Medium |
| Defensibility under questions | High | High | Medium (assumptions) |

## Recommendation (my judgment)

**Build one product, not three: ideas 1 + 2 as the engine, idea 3 as the "so what" button.**

> **"UPS Volume & Revenue Copilot"** — forecast, detect, explain, recommend. Tabs: *Forecast · Segments · RPP Radar · Briefing · What-if.*

Why: the brief literally lists all of them as one outcome. Ideas 1+2 reuse the same bridge and detector. Idea 3 is only a thin layer — **cut it first if time runs short** (show it as a static "next step" instead).

---

## Architecture

```
 shipment data (CSV / sample / synthetic, daily by segment × service)
        │
        ▼
 ┌─────────────────────────── deterministic layer (all numbers) ───────────────────────────┐
 │ clean + aggregate → forecast models (naive / calendar / GBM / Chronos-2) → backtest     │
 │ → intervals → decomposition → change-point detection → PVM + RPP bridge → ranked drivers │
 └──────────────────────────────────────────────┬──────────────────────────────────────────┘
                                                ▼
                                       FACTS (JSON, typed)
                                                ▼
                       LLM narrator (system prompt: "use ONLY these facts")
                                                ▼
                    verifier: every number in text must trace to FACTS  ──► reject / regenerate
                                                ▼
        UI: charts + briefing + recommendations (owner · action · trigger) + what-if sliders
```

**Principle:** the LLM never does arithmetic. It translates facts into language and recommendations.

---

## Scope guard — MVP vs stretch

| Tier | Include | Done when |
|---|---|---|
| **Must (T-4h→)** | Data loader (CSV + synthetic fallback) · baseline + 1 better model · backtest table · forecast chart with band · segment growth/decline table | You can show a forecast and its error |
| **Must** | RPP bridge (rate vs mix) + shift flags + generated briefing with verifier | One end-to-end "explain" click works |
| **Should** | 3 tagged recommendations (Ops / Finance / Marketing) | Each cites a number and a trigger |
| **Could** | What-if sliders · Chronos-2 challenger · hierarchy reconciliation | Only if everything above is solid |
| **Won't (say "next step")** | Live streaming feed · Teams/Copilot Studio integration · SHAP deep-dive | One slide: "path to production" |

---

## Evidence you can show (this is what separates you from "a chatbot")

1. **Backtest leaderboard** — model vs seasonal-naive, WAPE and bias, rolling origin.
2. **Interval coverage** — "the 80% band contained X% of actuals".
3. **Bridge identity** — "volume + mix + rate = total change, exactly" (a test in the repo).
4. **Planted-shift recovery** (synthetic) — "we planted 5 events; we found N, with M false alarms".
5. **Grounding check** — "the narrative was auto-verified: 0 ungrounded numbers".

> **Honesty rule:** results on synthetic data prove the *machinery works*, not that it is accurate on UPS data. Say it before the jury does. (In the starter kit, the calendar model's 1.8% WAPE on synthetic data is circular — it was fitted to similar structure.)

---

## Model plan (time-boxed)

1. **Minute 0–30:** seasonal naive + calendar regression (already in `starter/forecast.py`) → baseline numbers on real data.
2. **Next 60 min:** one challenger — **LightGBM with calendar/lag features** *or* **Chronos-2 zero-shot with covariates** (pick by what the team knows; Chronos-2 needs no tuning).
3. Compare on the same backtest; keep the winner (or average the top two). **Stop modeling after ~90 minutes.**

## Explanation plan

1. Choose period A vs period B (e.g. last 4 weeks vs same weeks last year; or last quarter vs previous).
2. `pvm_bridge(...)` by segment, then by service → volume / mix / rate $ and RPP rate / mix points.
3. Rank cells by absolute contribution; take the top 3–4 into `FACTS`.
4. LLM writes: **what changed → why → so what → 3 actions → confidence**.
5. `verify_numbers` rejects ungrounded numbers; retry once; otherwise show the structured facts only.

## Recommendation templates (so they sound specific)

| Trigger (from facts) | Owner | Example action |
|---|---|---|
| Large-account volume ↓ with stable RPP | Operations | Re-plan sort capacity for the lower base; review building utilisation |
| RPP ↑ mostly from **mix** (not rate) | Finance | Don't extrapolate RPP growth into the budget; it will fade as mix normalises |
| RPP ↑ from **rate/fuel** | Finance / Pricing | Check elasticity risk: watch segment volume for 4–8 weeks |
| SMB / healthcare growth above trend | Marketing | Shift acquisition spend to the segments with the highest yield and growth |
| Forecast band widens before peak | Operations | Hold flexible capacity (seasonal labor, contingency routes) |
| Ground Saver share ↑ | Finance / Marketing | Quantify RPP dilution; consider upsell offers |

(These are illustrative. Replace with UPS's own levers once you hear Q3.)
