# 07 — Five ideas, compared and ranked (for the REAL schedule)

> **Update (after the UPS briefing):** the product is now **customer-level** (see [08-ups-requirements.md](08-ups-requirements.md) and [09-action-plan-4-groups.md](09-action-plan-4-groups.md)). The global "volume vs revenue per piece" framing below is superseded; the research and methods still apply.

> Built from 4 parallel research passes (industry practice · papers · feasibility/data · pitch + UPS facts) on top of `docs/02`.
> **Scores are my judgment**, not measurements. Research was done on search snippets only (page fetching was blocked), so treat links as leads and verify what you put on a slide.

---

## 0. The real clock (from the organizers' email, Dec 3)

| Time | What | Use for |
|---|---|---|
| 10:00–10:30 | Welcome + keynote | Pick the idea + roles (don't wait for the end) |
| **10:30–12:00** | Ideation "pressure cooker" | **Build** (1h30). Ask UPS Q1–Q3 here |
| 12:00–12:10 | Partner elevator pitches | Listen for UPS's own words |
| 12:10–13:00 | Lunch | **~35 min extra build** |
| **13:00–15:00** | Prototyping + pitch prep | **Build until ~14:10, then pitch prep** |
| 15:00–16:30 | Pitches: **3.5 min + 3.5 min jury Q&A** per team | Your slot time is unknown — be ready at 15:00 |
| 16:30–18:00 | Awards + drinks | |

**Effective build time ≈ 3h20** (10:30–12:00, ~35 min at lunch, 13:00–14:10). **Freeze at 14:10.** Pitch prep gets 50 minutes. Everything below is sized to that.

---

## 1. What professional teams actually do (research summary)

Five patterns recur across production systems. Four are replicable today.

| Pattern | Who does it (confidence) | Replicable in ~2h? |
|---|---|---|
| **Contribution / dimension drill-down** for "why did it change" — compare two periods, rank which slices explain the change | LinkedIn ThirdEye · ThoughtSpot Spotter "why" · Power BI "Explain the increase" + Decomposition Tree (all documented, high) | **Yes — this is the core engine** |
| **Anomaly/shift detection against the forecast** (residual vs seasonality-aware threshold) | Uber's forecasting + alerting platform (high) | **Yes** (~1h) |
| **Probabilistic/segmented forecasts** (a band, not a single number) | Amazon supply-chain research (medium); Nixtla hierarchical tools (high) | **Yes** (bottom-up + interval) |
| **Finance-style driver bridges** (volume / rate / mix) | Standard FP&A practice; Pigment, Anaplan, Planful agents (vendor announcements, medium) | **Yes** — already in `starter/` |
| **LLM narrative + Q&A + what-if on top** | Pigment Analyst Agent, Planful AI Analyst, Databricks Genie, Snowflake Cortex Analyst (vendor, medium) | Narrative: **yes**. Free-form Q&A: **risky**. What-if: **only 2–3 sliders** |

**Pitch line the research supports:** *"Same architecture as ThirdEye, Uber's alerting and Power BI's 'explain the increase' — specialized to parcel volume and revenue per piece."* Cite only sources you can verify (Uber, LinkedIn ThirdEye, Microsoft Learn, ThoughtSpot, Nixtla were the high-confidence ones).

**Not found:** public detail on how UPS, FedEx, DHL or Flexport *explain* forecast changes. FedEx's "20–50% error reduction" and similar numbers are marketing claims.

### Techniques worth using (from the papers pass)

| Technique | Verdict | Why |
|---|---|---|
| **Order-independent (Shapley-style) split** of a KPI change, parts sum exactly | **USE** — implemented in `starter/attribution.py` | Removes "why price-first?" arguments; defensible to Finance |
| **Adtributor-style ranking** (few elements, explanatory power + surprise) | **USE** — simplified version in `rank_drivers()` | Produces a short ranked driver list, ideal input for the LLM |
| **Forecast-vintage attribution** ("why did the forecast change vs last week?") | **USE if time** (swap-and-average, ~1h) | Few competitors do this; a strong "wow" extra |
| **Compute-first, verify-after narration** | **USE** — `explain.verify_numbers` | Kills hallucinated numbers |
| **Chronos-2 zero-shot with covariates** | **MAYBE** as a challenger | No CPU timings found — benchmark before you rely on it |
| HotSpot/Squeeze multi-attribute search, tool-calling agent loops | MAYBE / SKIP | More failure modes than value in 3 hours |
| TimesFM, Moirai, TabPFN-TS | SKIP | Install friction, no clear win |
| Hierarchical MinT reconciliation | Bottom-up is enough | Say "MinT next" |

---

## 2. The five ideas

### Idea 1 — The "Why Engine" (auto-explained drivers briefing)
**One line:** pick two periods → the tool ranks *what* moved volume and RPP, splits it into **price vs mix vs volume**, and writes a **verified executive briefing with one action per team**.
**Analogy:** an analyst who has read every spreadsheet and hands you a one-page memo — and can prove every number.
**Build:** `rank_drivers` + `revenue_shapley` → facts JSON → LLM (or template fallback) → `verify_numbers` → briefing + Ops/Finance/Marketing actions.
**Inspired by:** ThirdEye, ThoughtSpot "why", Power BI "Explain", Pigment Analyst Agent.
**Already in repo:** ~70% (bridges, ranking, facts, verifier, prompts, tests).

### Idea 2 — The Segment Forecast Cockpit
**One line:** forecast volume **per customer segment** (with a band), a **backtest leaderboard**, and **growth/decline flags**.
**Analogy:** the control tower screen: where we're heading, how sure we are, who's up and who's down.
**Build:** `forecast.py` baseline + (optional) Chronos-2 challenger; bottom-up sum; Streamlit chart + table.
**Inspired by:** Uber/Amazon probabilistic forecasting.
**Already in repo:** ~60%.

### Idea 3 — The RPP Early-Warning Radar
**One line:** watches revenue-per-piece weekly, **flags significant shifts**, and each alert says *"+X% — Y is price, Z is mix"*.
**Analogy:** a smoke detector that also tells you what's burning.
**Build:** change-point or residual-vs-forecast flag + `rpp_shapley` per alert + alert cards (and a "weekly digest").
**Inspired by:** Uber's alerting, ThirdEye anomalies.
**Already in repo:** ~60% (detector is crude; expect false positives — tune the threshold).

### Idea 4 — The Capacity What-If Planner
**One line:** sliders (large-customer glide-down %, peak surge, rate change) → new volume band → "capacity gap" and a recommended action.
**Analogy:** a flight simulator for planners.
**Build:** re-run forecast with changed inputs + a labeled capacity assumption.
**Inspired by:** Anaplan/Pigment scenario planning.
**Already in repo:** ~20%. Needs a capacity rule UPS may not give you.

### Idea 5 — The Ask-the-Analyst Chat Agent
**One line:** type "Why did RPP rise in SMB last quarter?" and an LLM agent calls your analysis tools and answers.
**Analogy:** a data analyst you can chat with.
**Build:** tool-calling loop over 5–6 functions, guardrails, evals.
**Inspired by:** Genie, Cortex Analyst, Copilot.
**Already in repo:** ~15% (the tools exist; the agent doesn't).

---

## 3. Scoring (1–5 per criterion; weighted to 100)

Weights reflect a 3.5-min pitch + 3.5-min Q&A judged by UPS and Microsoft people, with ~3h20 to build and possibly no real data.

| Criterion (weight) | 1 Why Engine | 2 Cockpit | 3 RPP Radar | 4 What-If | 5 Chat Agent |
|---|:-:|:-:|:-:|:-:|:-:|
| Covers the brief (20) | 5 | 4 | 4 | 3 | 3 |
| **Doable in ~3h20** (25) | 4 | 5 | 4 | 3 | 2 |
| Demo impact in 3.5 min (20) | 5 | 3 | 4 | 5 | 4 |
| Works without real UPS data (15) | 4 | 5 | 3 | 3 | 3 |
| Holds up in jury Q&A (10) | 5 | 4 | 4 | 2 | 2 |
| Stands out vs what UPS already has (10) | 5 | 2 | 4 | 3 | 3 |
| **Weighted score (/100)** | **92** | **80** | **77** | **66** | **57** |

Formula: `score = Σ(weight × rating) / 5`.

---

## 4. The ranking — and why each sits where it does

### 🥇 1. Why Engine — 92
- **It is the part UPS says it lacks.** The brief says explanations currently need "extensive manual analysis". This replaces exactly that.
- **Most of it exists and is tested.** The risk is wiring and polish, not invention.
- **Defensible under questioning:** parts sum exactly, order-independent, numbers computed by code, LLM numbers verified.
- **Weakness:** if the narrative looks generic, it feels like "a chatbot". Fix: cite ranked drivers with numbers, always.

### 🥈 2. Segment Forecast Cockpit — 80
- **Safest and the most complete answer to "predict volumes".** Works on any data, including synthetic.
- **Why not first:** UPS already forecasts with ML (there is a patent), so alone it doesn't stand out; weakest demo.
- **Role:** build it as a **single tab** that feeds the Why Engine.

### 🥉 3. RPP Early-Warning Radar — 77
- **The most surprising demo moment** ("RPP +6% — only ~2 points is price") and matches UPS's "revenue quality over volume" strategy.
- **Why not higher:** depends on how much revenue detail you get (surcharges, weight, service); change-point false positives are a credibility risk on stage.
- **Role:** the **entry screen** to the Why Engine (an alert you click to explain). Same math, different front door.

### 4. Capacity What-If Planner — 66
- **Great to demo** (sliders move a chart), and it speaks to "optimize capacity".
- **Why only 4th:** capacity numbers are assumptions you can't defend without UPS rules; Q&A exposure is high ("where does 82% utilization come from?").
- **Role:** *only if* everything else is frozen and green. Otherwise show as a "next step" slide.

### 5. Ask-the-Analyst Chat Agent — 57
- **Looks impressive but is the riskiest build:** tool-calling loops, guardrails and evals don't fit in 3 hours, and free-form numbers are exactly how trust is lost.
- **Not unique:** Genie, Copilot and Cortex already do it, and the jury will have seen it.
- **Role:** skip. Mention "natural-language Q&A in Teams via Fabric/Foundry" as roadmap.

**Sensitivity (when the order changes):**
- UPS gives rich data (weight, surcharges, zone) → **Radar rises to #2**.
- UPS gives no data at all → **Cockpit and Why Engine rise further** (synthetic works), Radar falls.
- Team of 1–2 → build **Why Engine only** with a thin Cockpit chart.

---

## 5. What I recommend you do

**Don't choose one. Stack them:** the product is *"UPS Volume & Revenue Copilot"* with **Idea 1 as the spine**.

```
 Screen 1  Cockpit      (Idea 2)  forecast + band + segment growth/decline
 Screen 2  RPP Radar    (Idea 3)  weekly RPP, flagged shifts      -> click a flag
 Screen 3  Why Engine   (Idea 1)  ranked drivers + waterfall + verified briefing + 3 actions
 (stretch) What-if      (Idea 4)  2 sliders, only if frozen & green
```

### Clock plan (effective ≈ 3h20)

| When | Goal | Checkpoint (must be true to move on) |
|---|---|---|
| **10:30–10:50** | Choose idea (this doc), split roles, decide data path (§6), start Q1–Q3 | Everyone can run `python -I starter/demo.py` |
| **10:50–11:30** | **A:** data loaded + backtest. **B:** Streamlit skeleton on synthetic. **C:** drivers → facts JSON. **D:** deck skeleton + talk to UPS | Facts JSON printed for last-12m vs prior-12m |
| **11:30–12:00** | First end-to-end: click → briefing (LLM or template fallback) | A briefing appears in the app |
| **12:10–12:45 (lunch)** | Wire the 3 screens; waterfall chart; recommendation cards | Whole flow works without the terminal |
| **13:00–13:40** | Verifier + retry; role-based actions; planted-shift check; cached narrative | "0 ungrounded numbers" visible |
| **13:40–14:10** | Polish, edge cases, optional challenger or slider | **FREEZE 14:10** |
| **14:10–15:00** | Record backup video, finish deck, 2 timed rehearsals, Q&A drill | Run ≤ 3:30 twice |

**Cut order if behind:** what-if → Chronos challenger → forecast-vintage → fancy charts. **Never cut:** the bridge, the grounded briefing, the backup video, the rehearsals.

### Roles (adapt to team size)
- **A — Data/Model:** loader, forecast, backtest.
- **B — App/UI:** Streamlit screens + charts.
- **C — Insights:** attribution, facts, LLM, verifier.
- **D — Story:** UPS questions, deck, script, rehearsals (starts at 10:30, not 14:00).

---

## 6. Data decision (decide in the first 20 minutes)

```
Did UPS give a sample/extract?
 ├─ YES → map to  date, segment, service, pieces, revenue  (starter/adapters.validate_schema)
 └─ NO  → pick ONE:
          ├─ Synthetic generator (works offline, has planted events → lets you prove detection)  ← safest
          └─ Online Retail II (UCI, CC BY 4.0, ~43 MB xlsx, quantity × price) via adapters.online_retail_to_standard
             (needs `pip install openpyxl`; adapter is UNTESTED on the real file; do it only if WiFi works)
```

Backups found (unverified columns): DataCo Smart Supply Chain (Mendeley; best semantic fit — shipping mode + customer segment) and M5 via Zenodo (large; aggregate before use). Favorita has **no price**, so it can't give RPP.

**Be honest on stage:** *"Synthetic/sample data anchored to UPS's published aggregates; the pipeline is schema-agnostic and swaps to UPS data. The drivers shown demonstrate the method, not UPS findings."*

---

## 7. What is NOT achievable today (say so before the jury does)

- Real UPS data validation or accuracy claims on UPS ground truth.
- Causal "this price rise *caused* that volume drop" — attribution is **accounting, not causality**; use "associated with".
- Real-time streaming, authentication, production pipeline.
- Realistic parcel economics (zones, weight breaks, surcharges, fuel) from a retail proxy.
- A robust tool-calling agent with evals.
- Fabric/Power BI integration unless the organizers pre-provision a workspace.

---

## 8. Pitch adjustments for 3.5 + 3.5 minutes

- **Hook (UPS Q3 2026, cross-checked across several independent search results — still confirm in the 8-K):** U.S. average daily volume **15.6M, −3.3%**; U.S. RPP **+6.1%**; U.S. domestic revenue **+4.5%**; total revenue **+6.7% to $22.9B**. → *"Volume fell, yet revenue per piece rose. How much is real pricing, and how much is just losing low-yield volume?"*
- Sequence: hook (25s) → one-line solution (25s) → **live demo 90s** → trust/data honesty (30s) → value + pilot path (25s) → close/ask (15s).
- Q&A drill (3.5 min): real data? · how accurate? · what if wrong? · how does it integrate? · what's "significant"? Answers are in `docs/06`.
- Have one **named persona** and a **labelled, illustrative** impact estimate ("analysis from days to seconds — to be validated with your analysts"). Don't invent UPS internal numbers.

---

## 9. Caveats

- Research agents saw only search snippets; some arXiv IDs carried 2026 numbering and were not independently verified. Use papers as inspiration, not as citations on a slide.
- No public info was found about this event or the Soapbox Challenges platform → judging criteria unknown. **Ask the organizers.**
- The starter's detector flags a couple of false positives; a Chronos-2 challenger has no verified CPU timing; Online Retail II adapter is untested on the real file.

---

## 10. Honest check: is the Why Engine the "most wow" idea? (No — add a wow layer)

**Verdict:** the Why Engine is the best *risk-adjusted* bet (most doable, most defensible, closest to the brief). It is **not** the highest-ceiling idea on its own: a typed briefing next to a chart is what many teams will show ("forecast + LLM explains the dashboard"). The What-If sliders have more visual wow but collapse in Q&A. The winning move is to keep the Why Engine as the spine and add a thin layer that makes the demo *feel* like a product.

My own scoring in §3 gave the Why Engine a 5 on demo impact. That was generous; a more honest value is **3–4** until the layer below exists. Scores are judgment, and judging criteria are unknown.

### The wow layer (cheap, reuses the same engine)

| Priority | Addition | What the jury sees | Effort | Risk |
|---|---|---|---|---|
| **1** | **Live shock injection:** a button *"Simulate: largest account cuts 20%"* → forecast band shifts, flag appears, briefing rewrites itself in seconds | The system *reacting* to a change in front of them (closed loop: what happened → why → what to do) | ~45 min | Low: same functions, new input. **Say it is a simulated feed.** |
| **2** | **One headline metric: "How much of the RPP rise is price vs mix?"** (big number or split bar) | A memorable, quotable insight in the first 10 seconds. Label mix as "may fade" as an *interpretation*, not a fact | ~20 min | Low |
| **3** | **"Monday digest" preview**: the briefing formatted as a Teams/email message | Shows it fits the Microsoft world and real planner workflow | ~15 min (static mock) | Very low. Don't claim it is wired to Teams |
| 4 | Forecast-vintage ("why did the forecast move since last week?") | A rare feature few teams build | ~60 min | Medium — only if 1–3 are done |

### Rules for the demo
- **One continuous path:** open on the headline metric → click the shock button → watch it re-explain → show the 3 actions.
- **A working simple demo beats a broken impressive one.** Freeze at 14:10 and rehearse.
- Say "synthetic / sample data" in the first 20 seconds.


---

## 11. Re-ranking after the UPS briefing (customer-level)

UPS said the global total is not the point. They want **customers in absolute pieces**, **service levels 1/2/3 and switching with its revenue effect**, a **2027 forecast**, and a **monthly forecast-vs-actual loop with signals** (details in [08](08-ups-requirements.md)).

| Before | After | Why |
|---|---|---|
| 1. Why Engine (price vs mix headline) | **1. Customer Watchtower** = forecast per customer × level + movers + switching + feedback loop + department views | It is literally what they described. The Why Engine's bridge survives as the **revenue bridge** (customer volume · service switching · rate) |
| 3. RPP Radar | **Merged into the switching view** | "Revenue per piece falls when a customer downgrades" is the service-switching effect, now per customer |
| 2. Segment Cockpit | **Forecast screen**, but per customer and level | Same idea at the right granularity |
| 4. What-if | **Small add-on:** "what if customer X moves N% of level 1 to level 3" | Directly relevant to their question about high-volume downgrades |
| 5. Chat agent | Still skip | |

**What was built (see `prototype/`, `starter/`):** customer × level cube, absolute-pieces movers with the "percent trap", service-switch detection with revenue effect, an exact three-part revenue bridge, a top-down monthly forecast to Dec 2027, a 12-month backtest, the monthly correction loop, a watchlist, and four department briefs with the number check.

**Honest results (simulated data, so they show the machinery, not UPS accuracy):**
- Error at **total** level 2.2%, but **per customer 15.0%** and per customer × level 18.5%, against 6.1 / 20.5 / 26.1% for a "same month last year" guess. Customer-level error is several times the total error: say it out loud.
- The monthly correction cut customer-level error from 15.4% to 12.6% and left the total unchanged (2.3%). The strength was tested on the same data, so expect to retune.
- **Design lesson:** forecasting every service level separately re-extrapolated a *finished* downgrade (a flat customer showed +35%). Forecasting the customer total and splitting by its recent level mix fixed it (+0.2%) at similar accuracy. Mention this: it shows judgment.
- The engine surfaced **8 of 8** stories we planted. We planted them, so this proves the method works, not that real data will behave.
