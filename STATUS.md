# STATUS — live log for teammates

> Check this file first. Updated by the Claude session that prepared the repo; commit history shows every change.
> Branch: `claude/gracious-cannon-6tw8np`

## Schedule (Dec 3, Microsoft Schiphol)
10:30–12:00 ideation/build · 12:10–13:00 lunch (build ~35 min) · 13:00–15:00 prototype + pitch prep · 15:00–16:30 pitches (**3.5 min + 3.5 min Q&A**) · 16:30 awards.
**Freeze code at 14:10.**

## Done ✅
- [x] Challenge breakdown, research, UPS questions, ideas, event plan, pitch script (`docs/01`–`06`)
- [x] **Five ideas compared and ranked for the real schedule** (`docs/07-five-ideas-ranked.md`)
- [x] Starter kit: synthetic data, forecast + backtest, PVM/RPP bridge, change-points, verified-LLM layer
- [x] **Order-independent (Shapley) RPP/revenue attribution + Adtributor-style driver ranking** (`starter/attribution.py`)
- [x] Public-dataset adapter (Online Retail II → standard schema) (`starter/adapters.py`) — *untested on the real file*
- [x] 19 tests passing: `python -I -m unittest discover -s starter -p 'test_*.py'`
- [x] **Clickable front-end prototype** (`prototype/`): Why engine · Forecast · RPP radar · Digest + scenario button. Open `prototype/index.html`
- [x] UPS Q3 2026 headline numbers cross-checked across several sources (see `docs/02` §A1b)

## Recommended decision (needs team confirmation)
**Build "UPS Volume & Revenue Copilot"**: Idea 1 *Why Engine* as the spine + Idea 2 *Cockpit* (forecast tab) + Idea 3 *RPP Radar* (entry flags). What-if only if everything else is frozen and green.

**Wow layer (see `docs/07` §10):** (1) live "shock injection" button → instant re-explanation, (2) headline metric "price vs mix" share of the RPP rise, (3) Monday-digest preview. Why Engine alone is the safest bet, not the highest-ceiling one.

## To do at the event ⏳
- [ ] Confirm idea + roles (A data/model · B app/UI · C insights · D story)
- [ ] Ask UPS Q1–Q3 (`docs/03`); write down their exact words
- [ ] Decide data path (UPS sample → synthetic → Online Retail II) — `docs/07` §6
- [ ] Streamlit app with 3 screens (Cockpit · Radar · Why Engine) — **use `prototype/` as the design target; call the same `starter/` functions**
- [ ] Hook up an LLM (Azure OpenAI if provided) with the verifier + template fallback
- [ ] Record backup video after freeze; rehearse twice (≤ 3:30)

## Known issues / watch-outs ⚠️
- Change-point detector shows a couple of false positives on synthetic data → tune threshold or use `ruptures`.
- Synthetic-data accuracy is circular (model fits the same structure) → don't present it as UPS accuracy.
- Optional installs (`streamlit`, `plotly`, `lightgbm`, Chronos-2) are **not tested** — install and smoke-test early.
- UPS numbers are from search snippets; confirm in the SEC 8-K / UPS press release before quoting on stage.
- Event/Soapbox judging criteria unknown → ask organizers.

## Fixed along the way
- Per-dimension rate/mix was inconsistent (cross-segment mix leaked into "rate"). `attribution.aggregate_by` + `rank_drivers` now roll up the same finest-grain cells, so every view sums to the same totals (tests added).

## How to run
```bash
python -I starter/demo.py                      # synthetic end-to-end
python -I starter/demo.py path/to/file.csv     # your data (standard schema) or Online Retail II .xlsx/.csv
python -I -m unittest discover -s starter -p 'test_*.py'
```
Standard schema: `date, segment, service, pieces, revenue` (daily, one row per date × segment × service).
