# 02 — Research findings (with confidence levels)

> **How reliable is this?** Research was done through web search summaries on the day. Several sites
> (`ttnews.com`, `finviz.com`, `fortune.com`, `sec.gov`, `auto.gluon.ai`) were **blocked in this session**, so I could not
> open primary sources (earnings release, 10-K). Every UPS number below is **second-hand**.
> **Verify the headline numbers on UPS's investor-relations page before you put them on a slide.**
>
> Confidence tags: 🟢 consistent across sources · 🟡 single source or minor conflict · 🔴 unverified / conflicting

---

## A. UPS context — what is happening to the business

### A1. The story is "volume down, revenue per piece up" 🟡

| Item | What search results said | Confidence |
|---|---|---|
| Q3 2026 U.S. average daily volume | **-3.3% YoY to 15.6M** pieces (from 16.2M) | 🟡 |
| Q3 2026 U.S. RPP | **about +6.1%** (fuel surcharges, pricing, customer mix) | 🟡 |
| International | volume **-8.7%**, RPP **about +15%** | 🟡 |
| Amazon glide-down | Described as **completed July 28**; main driver of volume decline | 🟡 |
| Q4 2026 outlook | Revenue ≈ **$25.7B**, adj. operating profit ≈ **$3.3B**, U.S. ADV **lower YoY** | 🟡 |
| FY2025 RPP | **+7.1%** with growth in both Air and Ground (per the 10-K, as summarized) | 🟡 |
| Network | **45 buildings closed in H1 2026** (44 permanent), ~**$1.1B** driver-buyout separation costs, ~**$2.2B** savings as of Sep 30 (third-party summary of the 10-Q) | 🟡 |

### A1b — Cross-check update (second research pass, 11 searches, still snippets only) 🟢/🟡

The earlier revenue conflict is **resolved**: **+4.5% is U.S. domestic revenue ($14.87B)** and **+6.7% is total consolidated revenue ($22.9B)**; they are different measures, not a contradiction.

| Metric (Q3 2026, reported Oct 27) | Value | Confidence |
|---|---|---|
| U.S. average daily volume | **15.6M, −3.3% YoY** | 🟢 many sources agree |
| U.S. revenue per piece | **+6.1% YoY** | 🟢 (one outlet printed +15.0% / $14.29 — apparent error, ignore) |
| U.S. domestic revenue | $14.87B, **+4.5%** | 🟢 |
| Total revenue | **$22.9B, +6.7%** | 🟢 (incl. SEC 8-K Ex. 99.1 per search results) |
| SMB average daily volume | **+3.7%** | 🟡 single press summary |
| Healthcare | revenue > $3B for 3rd straight quarter | 🟡 |
| Q4 guidance | revenue ≈ $25.7B, adj. op. profit ≈ $3.3B, U.S. ADV lower YoY (**−1.3%** appears in one source only) | 🟡 |
| FY2026 guidance | raised: revenue ≈ $92.6B, adj. op. profit ≈ $8.75B | 🟡 |
| Amazon glide-down "completed July 28" | one source; may mix 2025/2026 reporting | 🔴 don't state on stage |
| Ground Saver, B2B | no Q3 2026 figure found | — |

Ignore Logistics Management / FreightWaves articles titled "Q3 revenue decline" — they describe **Q3 2025**.
Strategy theme (Q4 2025–Q1 2026 coverage): continue the Amazon glide-down, "Efficiency Reimagined"/network reconfiguration, and **grow higher-margin segments (SMB, healthcare, automotive, heavy air freight)** — i.e. *revenue quality over volume*.
Primary source cited by the research pass (not opened by me): `sec.gov/Archives/edgar/data/0001090727/000162828026067381/exhibit991-earningspressre.htm`.

**Why this matters for your solution:** with volume falling and RPP rising at the same time, UPS finance and ops *need* to know how much of the RPP rise is **real pricing power** versus **mix** (losing low-yield Amazon volume mechanically raises RPP). That is exactly the decomposition the challenge asks for. This is your pitch opening hook.

### A2. Industry context 🟡

- U.S. parcel volume hit a record **23.1B in 2025** (22.4B in 2024); Pitney Bowes projects ~**31B by 2031**. *(Statista chart citing Pitney Bowes.)*
- In H1 2026, **Amazon domestic volume rose while UPS and USPS fell** (ShipMatrix via FreightWaves) → market shift, not market decline.
- **Fuel surcharge is now a revenue lever, not just a pass-through** (TD Cowen/AFS Freight Index). Q2 2026: ground rates **+6.9% YoY**, average net fuel surcharge per package **+40% YoY**; analysts say ~three-quarters of the rise came from carriers rewriting surcharge tables, not diesel prices (carriers dispute this).
- **Billed weight keeps rising** (fewer light shipments, rating-rule changes), and **accessorial charges** are a preferred lever for increasing revenue per package.
- Pitney Bowes: revenue per parcel fell in 2023–24 (2024: $9.09, -0.6%), rose ~2.9% in 2025.
- Ti Insight: a mix shift toward lower-yielding volume depresses average RPP; B2B yields can be ~90% above B2C (German example).

**RPP driver checklist derived from this** (use it as your feature/explanation list):
`base rate / GRI · fuel surcharge · accessorials · billed weight · service mix (Air vs Ground vs Ground Saver) · customer mix (SMB / enterprise / Amazon / healthcare) · B2B vs B2C · zone / residential`

### A3. UPS already forecasts with ML 🟡

- A **UPS patent application (US20190156253A1)** covers ML volume forecasts **at different hierarchical levels**.
- UPS's Network Planning Tools use AI to forecast package volume and weight.
- Public detail is otherwise thin; the available academic work is not UPS-specific.

**Implication:** a plain "we trained a model" will not be novel to them. Treat **hierarchy (national → segment → service)** as table stakes and differentiate on **explanation, shift detection and actionability**.

---

## B. Forecasting methods — what to use

### B1. Candidate models

| Option | Strengths | Weaknesses / caveats | Role in your plan |
|---|---|---|---|
| **Seasonal naive** | Free, surprisingly hard to beat on stable series | Misses trend & events | **Mandatory baseline** |
| **Calendar regression** (trend + weekday + Fourier + holiday dummies) | Transparent, instant, handles known peaks | Linear | Starter kit includes it |
| **LightGBM / gradient boosting with covariates** | Strong when data is sufficient (the M5 competition cemented GBTs as top performers) | Needs feature engineering, tuning | Main "serious" model if you have real data |
| **Chronos-2** (zero-shot foundation model, 120M params, supports past + known-future covariates) | No training; ranked #1 on GIFT-Eval in its own paper (MASE skill 30.2%, vs TimesFM-2.5 29.5%, Moirai-2.0 27.2%); well-calibrated intervals in one independent energy benchmark; integrated into AutoGluon 1.5; model card lists Apache-2.0 | Benchmark numbers are **the authors' own**; test-data **leakage caveat** across foundation models; CPU speed not verified | Quick strong challenger; great "modern" story |
| **TimesFM-2.5, Moirai-2.0** | Similar zero-shot capability | Same caveats | Optional alternatives |
| **Prophet / SARIMA** | Familiar | Overconfident intervals in the energy benchmark (Prophet) | Only if the team already knows them |

🟡 **I found no published head-to-head of LightGBM vs Chronos-2/TimesFM/Moirai on demand data.** So don't claim a winner — **run a rolling-origin backtest on your own data and pick the best** (or average the top two). That experiment *is* a good slide: "we tested 3 approaches, here is the leaderboard".

### B2. Hierarchical forecasting 🟢

- Forecast every level (total, segment, service) **then reconcile** so parts sum to the total (**MinT / MinTrace**).
- **Nixtla `hierarchicalforecast`** implements MinTrace, ERM and probabilistic variants (Normality, Bootstrap, PERMBU, Conformal).
- Caveat: reconciled intervals can under-cover. Verify coverage in the backtest.
- Hackathon shortcut: forecast the **segment** level, sum up for the total, and say reconciliation is the production path.

### B3. Uncertainty 🟡

- Use **conformal-style prediction intervals** (e.g. EnbPI, adaptive conformal) — they are robust to distribution shift better than naive intervals. No source covers scenario/what-if conformal directly, so for what-if just rerun the forecast with changed covariates and keep the historical error band.
- Starter kit: `forecast.intervals_from_backtest` — empirical band from backtest error ratios (simple, honest, explainable).

### B4. What to measure

- **WAPE** (primary, robust to zeros), **bias %** (do we over- or under-forecast capacity?), **interval coverage** (does the 80% band contain ~80%?).
- **Rolling-origin backtest**, never a random split. State horizon (e.g. 28 days) and number of folds.

---

## C. Explaining the drivers — the differentiator

### C1. The pattern the research converges on 🟢

> **Deterministic code computes every number → structured "facts" → LLM writes the narrative from facts only → a verifier rejects any number not in the facts.**

Supporting findings:
- Tools that do arithmetic/aggregation reduce LLM computation errors (LifeAgentBench); typed tool schemas turn "retrieval by generation" into "retrieval by execution"; a **pre-check that flags numeric answers with no grounding tool call** is a cheap guardrail (Grid-Mind).
- An open-source "Causal Revenue Analytics Engine" does exactly this split: **PVM bridge first, LLM for insights second**.
- Un-grounded LLM explanations of time series can be "factually incorrect, temporally inconsistent, or unsupported by data". Fix: justify changes **by reference to observed history and external context**.
- In a factorial study of 660 explanations, **which LLM you use mattered more than the XAI method or prompt**, and **chain-of-thought hurt** in that setting → use a strong model, keep the prompt tight and structured.
- Another 2026 study: LLM narratives can act as **"trust heuristics rather than decision aids"** → pair every narrative with the *numbers and a confidence/what-would-change-my-mind line*, so people don't trust fluent text blindly.

### C2. Price–Volume–Mix (PVM) and the RPP bridge 🟡

- Standard finance technique: split Δrevenue into **Volume**, **Mix**, **Rate (price)**.
- Gotchas from practitioner sources: the **order of decomposition changes attribution**; mixing units of measure **skews the mix term**; filter **new / discontinued** items; PVM is "high-level" and needs **drill-down** for causes.
- Vendor claims ("AI tests all hypotheses at once") are marketing, not evidence.
- **Implemented in `starter/pvm.py`** with exact-sum identity tests. The **RPP bridge** (`Rate_rpp + Mix_rpp = ΔRPP`) is the piece that answers "why did RPP move?" directly.
- Drill-down order for RPP: segment → service → (if data allows) zone / weight band / surcharge type.

### C3. Driver attribution for the forecast itself 🟡

- **SHAP on a time-series model** is tricky (autocorrelation, lags). Use a **surrogate model** and **per-series normalization**; time-series SHAP variants (WindowSHAP, Vector SHAP) reduce lag fragmentation.
- Hackathon-friendly alternative: **explain via decomposition** (trend / weekly / annual / peak / event components) — easier to show and to trust than SHAP bars. Use SHAP only if you go with LightGBM and have time.

### C4. Shift detection 🟡

- **Offline** (audit a past period): **PELT** via `ruptures` — exact optimum for a penalised cost.
- **Online** (monitor a live feed): **Bayesian online change-point detection** (Adams & MacKay); the Python ecosystem is less consolidated.
- The **penalty/threshold dominates false positives** — expose it as a slider and show precision on planted shifts.
- Research precedent for the whole idea: *"LLM-Augmented Changepoint Detection: ensemble detection + automated explanation"* (arXiv 2601.02957).
- ⚠️ **Honest note from the starter kit:** on the synthetic data, my simple detector found the true Jan rate steps and the fuel shock, but also flagged two small (~1.4%) shifts that are not planted events. That is the false-positive problem in practice — tune it, or use `ruptures`, and always show magnitude.

---

## D. Microsoft angle (the event is at Microsoft) 🟡

- **Fabric data agents** can be added as a connected agent in **Copilot Studio**, or as a knowledge source for an **Azure AI Foundry** agent (limit: one Fabric data agent per Foundry agent; the Copilot Studio combination is validated only for **Teams**).
- A Microsoft retail demo series connects Copilot Studio → Fabric Data Agent → Foundry Prompt Agent. No forecasting-agent demo found; Nixtla **TimeGEN-1** on Fabric exists.
- **How to use it:** don't wire the whole stack in a hackathon unless organizers provide it. Put it on the **"deployment path" slide**: *"planners ask the forecast agent in Teams; it runs on Fabric/OneLake data and Foundry."* **Ask organizers what Azure/OpenAI access and credits you get.**

---

## E. Hackathon pitch research 🟢

- Typical judging dimensions: **innovation, technical execution, impact, presentation/design, feasibility**. Find the actual rubric and study it. Don't over-optimize one dimension.
- 2–3 minute pitch = **problem → solution → impact**; three minutes is enough for a prototype, the hard part, and next steps.
- **A simpler project the judges understand beats a stronger one with a confusing demo** (JetBrains judge notes).
- Show **one continuous product flow**; **pre-record a backup video**; demo only scenarios that work; **dry-run with people like the judges**; test display/audio early; ask on arrival **how presentations will be made**; **never run over time**.
- Judges usually don't review code → polish the **story and the demo**, not the repo (but keep the repo clean for credibility).

---

## F. What I could not find / verify

- No public UPS shipment-level data → real data must come from UPS (question 1). Public proxies (Pitney Bowes Parcel Shipping Index, ShipMatrix/FreightWaves volume reports, Census e-commerce, FRED, BTS) exist, **but the searches did not confirm the dataset pages**; check them if UPS gives no data. The **M5** forecasting dataset is a good dry-run for the pipeline, not for UPS-specific insight.
- Didn't see the **vibe-coding presentation** attached to the organizers' email or the **Soapbox platform** page → read both tonight; they may state the judging criteria.
- No source on **residential/delivery-area surcharge** magnitudes.
- Q3 2026 UPS figures: conflicting across sources (see A1).

---

## Sources

**UPS / industry**
- [UPS expects holiday volume dip after Amazon reductions — TT News](https://www.ttnews.com/articles/ups-earnings-q3-2026)
- [UPS Q3 2026 earnings call transcript — Fortune](https://fortune.com/company/ups/earnings/q3-2026/)
- [UPS releases 3Q 2026 earnings — Finviz](https://finviz.com/news/408496/ups-releases-3q-2026-earnings)
- [UPS reports Q3 revenue decline, amid strong pricing and lower volumes — Logistics Management](https://www.logisticsmgmt.com/article/ups_reports_q3_revenue_decline_amid_strong_pricing_and_lower_volumes/Pricing)
- [UPS Form 10-K FY2025 — SEC](https://www.sec.gov/Archives/edgar/data/0001090727/000162828026008432/ups-20251231.htm)
- [UPS closes 44 buildings under network reconfiguration (10-Q summary)](https://www.autobound.ai/companies/ups/10-q/ups-permanently-closes-44-buildings-under-network-af68f5d1)
- [UPS 2026 closures — Supply Chain Dive](https://www.supplychaindive.com/news/ups-2026-closures-layoffs-building-locations/812344/)
- [Parcel shipping costs approach record high as extra charges stack up — FreightWaves](https://www.freightwaves.com/news/parcel-shipping-costs-approach-record-high-as-extra-charges-stack-up)
- [Fuel surcharges push parcel shipping rates near record high — FreightWaves](https://www.freightwaves.com/news/fuel-surcharges-push-parcel-shipping-rates-near-record-high)
- [Parcel volume in the United States — Statista](https://www.statista.com/chart/amp/36733/parcel-shipping-volume-in-the-united-states/)
- [Pitney Bowes Parcel Shipping Index 2026](https://www.pitneybowes.com/content/dam/pitneybowes/us/en/shipping-index/dmr-5127-parcel-shipping-index-report-2026-ebook.pdf)
- [How is B2C growth influencing parcel yields — Ti Insight](https://www.ti-insight.com/briefs/how-is-b2c-growth-influencing-parcel-yields/)
- [UPS patent: volume forecasts for hierarchical levels via ML](https://patents.google.com/patent/US20190156253A1/en)
- [Parcel arrival forecasting at logistics hubs (arXiv 2602.03135)](https://arxiv.org/html/2602.03135v1)

**Forecasting**
- [Chronos-2: From Univariate to Universal Forecasting (arXiv 2510.15821)](https://arxiv.org/pdf/2510.15821)
- [Chronos-2 model card (Hugging Face)](https://huggingface.co/autogluon/chronos-2)
- [GIFT-Eval benchmark (arXiv 2410.10393)](https://arxiv.org/pdf/2410.10393)
- [Time-series foundation models for energy load forecasting (arXiv 2602.10848)](https://arxiv.org/html/2602.10848)
- [HierarchicalForecast: reference framework (arXiv 2207.03517)](https://arxiv.org/html/2207.03517v6)
- [Reconciling hierarchical forecasts via Bayes' rule (arXiv 1906.03105)](https://arxiv.org/pdf/1906.03105)
- [Conformal prediction algorithms for time series: methods and benchmark (arXiv 2601.18509)](https://arxiv.org/html/2601.18509v1)
- [Foundation models for time series: application in conformal prediction (arXiv 2507.08858)](https://arxiv.org/pdf/2507.08858)

**Explanation / drivers**
- [From XAI to stories: factorial study of LLM-generated explanation quality (arXiv 2601.02224)](https://arxiv.org/html/2601.02224)
- [Quality without usefulness: LLM XAI narratives as trust heuristics (arXiv 2605.26770)](https://arxiv.org/pdf/2605.26770)
- [Enhancing SHAP interpretability with LLMs (arXiv 2409.00079)](https://arxiv.org/pdf/2409.00079)
- [Causal Revenue Analytics Engine (PVM + LLM)](https://mangalaci.github.io/2025/02/15/causal-revenue-analytics-engine.html)
- [Quantifiable approach to price-volume-mix analysis — FTI Consulting](https://www.fticonsulting.com/en/canada/insights/white-papers/quantifiable-approach-price-volume-mix-analysis)
- [How to do the Price-Volume-Mix waterfall right](https://medium.com/quickai-app/how-to-do-the-price-volume-mix-waterfall-right-6723f5ed2920)
- [ruptures: change point detection in Python (arXiv 1801.00826)](https://arxiv.org/pdf/1801.00826)
- [LLM-augmented changepoint detection (arXiv 2601.02957)](https://arxiv.org/pdf/2601.02957)
- [LifeAgentBench (arXiv 2601.13880)](https://arxiv.org/pdf/2601.13880)
- [Grid-Mind (arXiv 2602.20683)](https://arxiv.org/pdf/2602.20683)

**Microsoft stack**
- [Fabric data agent + Copilot Studio](https://learn.microsoft.com/en-us/fabric/data-science/data-agent-microsoft-copilot-studio)
- [Fabric data agent + Foundry](https://learn.microsoft.com/en-us/fabric/data-science/data-agent-foundry)

**Hackathon pitching**
- [How to win a hackathon: notes from the judging table — JetBrains](https://blog.jetbrains.com/ai/2026/06/how-to-win-a-hackathon-notes-from-the-judging-table/)
- [Tips for winning hackathons — Microsoft](https://learn.microsoft.com/en-us/archive/blogs/matt-harrington/tips-for-winning-hackathons)
- [Hackathon demo and presentation tips: pitch in 3 minutes](https://blogs.reskilll.com/hackathon-demo-presentation-tips-pitch-3-minutes-win-2026/)
