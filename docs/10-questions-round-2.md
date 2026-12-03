# 10 — Questions for UPS, round 2 (after their briefing)

> They already answered most of round 1 (`docs/03`). These are the questions that **change what you build**. Ask the **top 3 first**; the rest are backups.
> Write down the exact answers in `STATUS.md` so every group sees them.

## Top 3

### 1. The data file: "Can we get the file now, and what exactly is in it?"
> *"What are the columns, how many customers, and is it daily or monthly? Which months exactly (Jan 2024 to Oct 2026?)? Are customer names anonymised? What do service levels 1, 2 and 3 mean, and does revenue include surcharges and fuel?"*

**Why:** decides the whole pipeline, whether Operations gets daily or only monthly, and whether our revenue-per-piece numbers match their definition. **If the answer is "later", get a 20-row sample file now** so the loader can be built.

### 2. "How do you judge a forecast today, and what is 'worth watching'?"
> *"What accuracy do you accept at customer level, and what do you compare against? And what size of change makes you say 'keep an eye on this customer': a number of pieces per day, or a share of your total?"*

**Why:** gives the target error (the number to beat), the **materiality threshold** for signals, and the headline metric for the pitch.

### 3. "What exactly is a service-level switch in your data?"
> *"When a customer 'switches from 1 to 3', is that a contract change at a date, or do we only see their volume moving between levels? Does the same customer use several levels at once? Does it happen seasonally?"*

**Why:** decides whether we detect **switches as events** or **infer them from share shifts**. Our current method infers them from share shifts.

## Backups

| Topic | Question | Why it matters |
|---|---|---|
| Staffing | "How do you turn volume into staffing today (pieces per person-hour? by priority?)" | Lets Operations see staffing, not just volume. Otherwise we only show pieces per day. |
| Engineering | "When you say 'most efficiently', what is being optimised: routes, sorting, building capacity, priority lanes?" | The Engineering view is still a guess. |
| New / lost customers | "For 2027, do you know about new contracts or customers leaving? Can we feed that in?" | History cannot predict it. |
| Prices | "Are rate increases for 2027 known? Should the revenue forecast include them?" | We hold revenue per piece flat unless told. |
| Percent example | "You said 1% of 1,000 per day is 100. Did you mean 10 per day, or 10%?" | Settles the materiality rule. |
| Confidentiality | "Can real customer names appear on screen, or must we anonymise?" | Affects the demo. |
| Demo | "Do you want to see it at 15:00, and what would make you say 'we'd pilot this'?" | The success test. |

## What to say first (30 seconds)

> *"We understood you want customer-level forecasts in absolute pieces, with service-level switching and its revenue impact, and a monthly loop that adjusts the forecast and raises signals. Could you send the data file now, even a small sample, and tell us the three things that most change the plan: granularity, how you judge accuracy, and what a service switch looks like in your data?"*

## Ask the organizers (not UPS)

- Can the data be shared with the whole team (8 students)? Is there a place to put it that is not public GitHub? (**Do not commit the real data file to the repo.**)
- Is there Azure/LLM access, or should we use a template for the briefing?
