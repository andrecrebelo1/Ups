# 08 — UPS requirements (distilled from their briefing)

> Distilled from the UPS contact's spoken briefing on Dec 3. **No transcript or raw material is stored in this repo** (team rule); this is a summary only.
> Anything marked **(unclear)** is our reading, to confirm. This **supersedes parts of `docs/01–07`**: the product must be **customer-level**, not global.

## The goal in one paragraph

UPS wants a tool that **forecasts volume per customer and per service level, for 2027**, and tells each department **which customers are growing or declining, in actual pieces**, **who is switching service level** (especially from high priority to low priority), and **what that does to revenue**. Every month the real numbers are compared with the forecast, the next month's forecast is adjusted, and the tool raises **signals** ("keep an eye on this customer, it moves your total").

## Who needs what

| Department | Need |
|---|---|
| **Operations** | Know the **planned volume** to prepare **staffing** |
| **Engineering** | Work **as efficiently as possible** **(unclear what exactly is optimised; ask)** |
| **Finance** | Know the **volume and revenue** and the **risk** |
| **Marketing** | Know **which customers are growing or declining**, to prepare and set goals |

## Core requirements

1. **Customer level, not global.** A total of "+4%" or "−4%" is not the point. If the total grows 4%, they want to know **which customers** drive it, or whether **one customer grows 50%**, and on which service level.
2. **Absolute numbers beat percentages.** A customer going from 1 to 5 packages a day is +500% but irrelevant; a customer at 1,000 a day moving 1% matters more. *(Check: 1% of 1,000 a day is 10 a day, but the figure given was 100, so it was a slip or something else was meant. The principle is clear; confirm the number.)* → **Rank by pieces per day; show % only as context.**
3. **Service levels 1, 2, 3** (1 = highest priority). Customers can **switch from high to low priority**, and a switch **lowers revenue per package**. A high-volume customer moving from level 1 to level 3 is **very important** to them. → Track **which levels are switching** and the **revenue effect**.
4. **Forecast as accurately as possible, at customer × service level. Horizon: 2027.**
5. **Feedback loop.** Each month actuals are compared with the forecast and the next month's forecast is adjusted. They want **signals** that flag customers with a large impact on the total.
6. **Output:** a tool that predicts the future, with a dashboard. A team member (Montes) works in **Python with Dash** and Claude and publishes a link that opens in a browser tab. A **machine-learning model** is welcome, as is an understanding of **how it turns into user value**.

## The data (as described)

- **Customer-level**, **split by service level**, with the **revenue for each customer × service**.
- Data for **2024 to 2026**, **up to the end of October** (from memory). Almost three years.
- **Not stated:** daily vs monthly, number of customers, anonymised or not, what the three levels mean, whether revenue includes surcharges. → ask (`docs/10`).

## What this changes in our plan

| Before (docs 01–07) | Now |
|---|---|
| Global hook: "volume −3.9%, revenue per piece +$0.36" | **Not the story.** UPS said the global % is not the point. Lead with **customers** |
| 4 segments | **Dozens to hundreds of customers** × **service level 1/2/3** |
| Rank drivers by contribution per piece or percent | **Rank by absolute pieces per day**, with materiality; show the "% trap" |
| Price vs mix headline | Revenue change split into **customer volume · service switching · rate** (exact identity) |
| 28-day forecast | **Monthly forecast to Dec 2027** per customer × service level, error measured **at customer level** |
| One-way forecast | **Monthly feedback loop**: actual vs forecast → adjusted next month → **watchlist signals** |
| Streamlit app | **Dash** (Montes); `prototype/` is the design target |
| Four audiences, loosely | **Four department views**: Operations, Engineering, Finance, Marketing |

What survives: the **order-independent bridge**, the **grounded narrative + number verifier**, the **backtesting discipline**, the honesty about simulated data.

## Mapping to the engine

- *segment* → **customer**; *service* → **service level (1/2/3)**.
- "Mix" is now two things: **between customers** (a big low-yield customer shrinks) and **within a customer** (service switching). The second is what UPS cares about, so it gets its own number: the **switching effect** (revenue change if the customer's volume stayed fixed but its level mix moved).
- Forecasting becomes **many sparse monthly series** (about 34 months each). Shrink noisy small customers, forecast big ones individually, group the long tail.

## Risks this introduces

- **Sparse, noisy series** at customer × service. Total error will look fine while customer-level error is much larger. Report both.
- **Only about 2 seasonal cycles** of history.
- **New customers and churn** in 2027 cannot be learned from history. Say "existing customers only".
- **Granularity:** Operations needs daily or weekly for staffing, but the data may be monthly. Ask.
- **Real customer names** may be confidential. Anonymise on screen.
