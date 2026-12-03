# 05 — Event-day plan (time use + vibe coding)

> **Update (after the UPS briefing):** the product is now **customer-level** (see [08-ups-requirements.md](08-ups-requirements.md) and [09-action-plan-4-groups.md](09-action-plan-4-groups.md)). The global "volume vs revenue per piece" framing below is superseded; the research and methods still apply.

> **Real schedule (organizers' email, Dec 3):** 10:30–12:00 ideation/build · 12:10–13:00 lunch (≈35 min extra build) · 13:00–15:00 prototype + pitch prep · 15:00–16:30 pitches (**3.5 min + 3.5 min Q&A**) · 16:30 awards.
> **Effective build ≈ 3h20 → freeze at 14:10 → 50 min for pitch.** The clock-time plan lives in [`07-five-ideas-ranked.md`](07-five-ideas-ranked.md) §5 and supersedes the percentage table below. Team size and your pitch slot are still unknown.

---

## Tonight (before the event)

- [ ] Read the **Soapbox challenge page** again + the **vibe-coding presentation** (it may reveal the judging criteria and allowed tools).
- [ ] Clone this repo. Run `python -I starter/demo.py` and the tests — confirm it works on the laptop you'll bring.
- [ ] `pip install` the extras you might use (see `requirements.txt`): `streamlit plotly` (UI), `lightgbm` (model). Test import. Install **before** the venue Wi-Fi is the bottleneck.
- [ ] Get an **LLM key** working (or confirm the event provides Azure OpenAI). Test one call end-to-end, including the verifier.
- [ ] Verify the 4–5 UPS headline numbers you'll cite on **UPS investor relations** (see `docs/02` §A1).
- [ ] Prepare your 3 questions (`docs/03`) and 3 ideas (`docs/04`) — organizers asked for them.
- [ ] Pre-write the pitch skeleton (`docs/06`). Charge everything. Bring HDMI/USB-C adapters.

---

## Team roles (adapt to team size)

| Role | Owns | If only 2 people |
|---|---|---|
| **Data/Model** | loader, forecast, backtest, intervals | Person A |
| **Insights** | bridge, change-points, facts → LLM, verifier | Person A (after model) |
| **App/UI** | Streamlit app, charts, polish | Person B |
| **Story/Pitch** | questions, deck, script, demo path, Q&A prep | Person B (starts early!) |

**Rule:** the *Story* person starts the deck in hour 1, not hour 5. Pitches built last are bad pitches.

---

## Time budget (clock times — supersedes the earlier percentage plan)

| When | Goal | Gate to move on |
|---|---|---|
| 10:30–10:50 | Choose idea, roles, data path; start UPS Q1–Q3 | Everyone runs `python -I starter/demo.py` |
| 10:50–11:30 | A: data + backtest · B: UI skeleton · C: drivers → facts · D: deck + UPS chat | Facts JSON for last-12m vs prior-12m |
| 11:30–12:00 | First end-to-end click → briefing | Briefing visible in the app |
| 12:10–12:45 (lunch) | Wire 3 screens, waterfall, action cards | Flow works without the terminal |
| 13:00–13:40 | Verifier + retry, role actions, cached narrative | "0 ungrounded numbers" shown |
| 13:40–14:10 | Polish, edge cases, optional challenger/slider | **FREEZE 14:10** |
| 14:10–15:00 | Backup video, deck, 2 timed rehearsals, Q&A drill | Run ≤ 3:30 twice |

Cut order if behind: what-if → challenger model → forecast-vintage → extra charts. **Never cut:** backtest, bridge, grounded explanation, rehearsal.

---

## Using vibe coding effectively

Vibe coding = describe the app in natural language and let the AI write code. Works great for UI, glue code and charts; **dangerous for the numbers.** Rules:

1. **Vertical slices, not a big spec.** Ask for one thing that runs (`load → forecast → plot`), run it, then add the next.
2. **Keep the deterministic core out of the vibes.** `starter/pvm.py`, `forecast.py` and `changepoint.py` are tested — import them; don't let the AI rewrite them. If it edits them, **rerun `python -I -m unittest discover -s starter -p 'test_*.py'`**.
3. **Give the AI the interface, not the idea.** Paste the function signatures and the column schema (`date, segment, service, pieces, revenue`).
4. **Commit after every working slice** (`git commit`), so a bad generation is a 5-second rollback.
5. **Ask for failure handling** (missing columns, empty period, one-day data) — demos die on `KeyError`.
6. **Test with the planted data**: if the AI's code can't recover the planted shifts, it's wrong.

Example prompts:

```text
Build a single-file Streamlit app (app.py). Import from starter/: synth_data.make_synthetic,
forecast.daily_series/calendar_ols/rolling_backtest/intervals_from_backtest, pvm.pvm_bridge,
changepoint.detect_mean_shifts, explain.build_facts/explain.
Tabs: Forecast (line + 80% band + backtest table), Segments (growth/decline bar),
RPP Radar (weekly RPP line with flagged shifts + rate-vs-mix waterfall), Briefing (generated text + the facts used).
Sidebar: CSV upload (date, segment, service, pieces, revenue), period selectors, significance slider.
Do not compute metrics yourself; only call the functions. Handle empty selections gracefully.
```

```text
Write a function llm_call(prompt)->str using <provider>. Temperature 0. After the call run
explain.verify_numbers; if any ungrounded number, retry once with the offending numbers
listed and the instruction "remove or replace them with numbers from FACTS". Otherwise show facts only.
```

```text
Add a waterfall chart (plotly) for revenue_bridge: base → volume → mix → rate → new revenue,
and a second one for rpp_bridge. Label every bar with $M or $/piece.
```

---

## During the event — habits that win

- **Write the hero sentence on a whiteboard.** Every feature must serve it.
- **Timebox decisions** (10 min max on tool/model choices).
- **Keep a "demo script" file** and run it every hour. A demo that works at hour 3 can silently break at hour 6.
- **Have a fallback for every external dependency** (LLM down → show cached narrative; data missing → synthetic).
- **Talk to UPS again** mid-way with a 60-second preview: *"Is this the kind of explanation your analysts need?"* Their reaction is free jury feedback.
- **Eat, hydrate, rest** during Phase 4 — the last 20% is lost to exhaustion, not to code.

---

## Before you pitch

- Backup **screen recording** of the full demo (works with no Wi-Fi).
- A **cached LLM narrative** in the repo in case the API fails live.
- Browser zoom ≥125%, notifications off, dark mode only if the room is dark.
- One person drives the demo, another talks. Don't both do both.
