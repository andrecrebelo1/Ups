# 05 — Event-day plan (time use + vibe coding)

> I don't know the event length, team size or pitch slot. The plan below is in **fractions of the available time** plus clear **gates**. Fill in the real clock times in the first 5 minutes.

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

## Time budget (percent of available time)

| Phase | % | Goal | **Gate to leave the phase** |
|---|---|---|---|
| **0. Listen + frame** | 0–8% | Ask Q1–Q3, read the data, agree on the hero story | One sentence: *"We help [user] decide [decision] by [how]."* |
| **1. Data + baseline** | 8–25% | Load data (real or synthetic), seasonal-naive + calendar baseline, backtest table | Forecast chart + WAPE on screen |
| **2. Explain engine** | 25–50% | RPP/PVM bridge, shifts, facts → LLM → verifier | Click "Explain" → correct, grounded paragraph |
| **3. UI + recommendations** | 50–70% | Streamlit tabs, recommendation cards | Whole flow runnable without terminal |
| **4. Challenger + extras** | 70–78% | Chronos-2/LightGBM challenger *or* what-if slider (pick one) | Optional; skip if Phase 3 is shaky |
| **5. FREEZE** | **78%** | **No new features.** Bug-fix + data-path only | Demo path works 3× in a row |
| **6. Pitch** | 78–100% | Deck finalised, **record backup video**, 2 full rehearsals, Q&A prep | Timed run ≤ the slot |

If you fall behind, **cut in this order:** what-if → challenger model → hierarchy → extra charts. **Never cut:** backtest, bridge, grounded explanation, rehearsal.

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
