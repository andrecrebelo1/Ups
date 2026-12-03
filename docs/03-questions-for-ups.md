# 03 — Questions to ask the UPS team

> **Rule:** you get maybe 10 minutes with them. Ask **three** questions that each *change what you build*. Everything else is noise.
> Write down their exact words — reuse their vocabulary in the pitch ("revenue quality", "glide-down", etc.).

---

## The three questions (in priority order)

### Q1 — Data: "What can we actually work with today?"

> *"What data are we allowed to use — and at what granularity and history? Is there a sample extract and a data dictionary? And how exactly do you define RPP and the customer segments (does RPP include fuel surcharge and accessorials)?"*

**Why it matters:** this decides real vs. synthetic data, which model is viable, and whether your RPP bridge uses the right definition. A wrong RPP definition invalidates your explanations.

**Listen for:** daily vs. weekly · shipment-level vs. aggregated · years of history · segment names · confidentiality limits · whether "real-time" means hourly, daily or a stream.

**If the answer is "no data":** say so out loud in the pitch, use the synthetic generator with *planted* events, and show the pipeline accepts a CSV with the same columns (`date, segment, service, pieces, revenue`).

---

### Q2 — Decision: "Which decision should this change, and how will you judge success?"

> *"Which single planning decision would you most like this to improve — weekly capacity and staffing, monthly revenue forecasting, pricing reviews, or something else? At what horizon and level (national, region, building)? And what does 'good' look like: the forecast error you accept today, or the analyst hours you'd like to save?"*

**Why it matters:** it picks your hero use case, forecast horizon and headline metric. It also gives you the **"before" number** for your impact claim ("from X days of analysis to 30 seconds").

**Listen for:** horizon (daily / weekly / quarterly) · who consumes it (Ops, Finance, Marketing) · current accuracy · current time spent · what the jury will compare against.

---

### Q3 — Explanation: "When volume or RPP moves, how do your analysts figure out why?"

> *"Walk me through the last time volume or RPP surprised you. Which drivers do analysts check first and in what order — Amazon, fuel surcharge, weight, service or customer mix, pricing changes, weather? Which of those are not in your shipment data?"*

**Why it matters:** this is the **specification of the product**. Their checklist becomes your explanation engine's drill-down order and your recommendation templates. Drivers not in the data (weather, macro, promotions) become *external covariates* or an explicit "unknown" in the output.

**Listen for:** the order they investigate · what counts as a "significant" shift (e.g. ±2% RPP?) · whether Finance and Ops want different explanations.

---

## Backup questions (only if time remains)

| Topic | Question |
|---|---|
| Baseline | "What do you forecast with today, and how accurate is it? That's the number we should beat." |
| Hierarchy | "Do forecasts need to add up across segment → service → region?" |
| Real-time | "How fresh must the signal be — same-day pickups, or weekly refresh?" |
| Constraints | "Any restrictions on using external data, cloud LLMs or specific tools in the prototype?" |
| Jury | "What would make you say 'we'd pilot this'?" |
| Peak | "How do you treat peak season and one-off events in planning today?" |

---

## Questions to ask the *organizers* (not UPS)

1. How long is the pitch and Q&A? Who is on the jury (technical, business)? Is there a **written rubric**?
2. What compute/LLM access is provided (Azure OpenAI, Copilot, credits)? Is outbound internet allowed?
3. How will presentations be delivered (own laptop, HDMI, shared deck)?
4. Team size limit and code-submission requirements (repo? slides?).

---

## What *not* to ask

- Anything answerable from the internet (e.g. "how many packages does UPS ship?").
- "What do you want us to build?" — too open; you want to *shape* their answer with Q2.
- Compliance or legal detail unless they raise it.
