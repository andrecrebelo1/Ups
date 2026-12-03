# UPS Challenge — Data & AI Summit playbook

> **New here? Start with [GETTING-STARTED.md](GETTING-STARTED.md)** (5 minutes), then [docs/08-ups-requirements.md](docs/08-ups-requirements.md) (what UPS asked for) and [docs/09-action-plan-4-groups.md](docs/09-action-plan-4-groups.md) (who does what). Git help: [GIT-CHEATSHEET.md](GIT-CHEATSHEET.md). Team: [TEAM.md](TEAM.md).

Prep kit for the **UPS partner challenge** at the Data & AI Summit (Microsoft): *AI-powered volume forecasting that explains its own drivers.*

## TL;DR

**The challenge:** UPS analysts spend days manually working out *why* volume and revenue-per-piece (RPP) moved. Build an AI solution that **forecasts volume, flags trend and RPP shifts, explains the drivers automatically, and recommends actions** for Operations, Finance and Marketing.

**The winning angle:** forecasting is table stakes (UPS already does ML forecasting). The differentiator is the **automatic, trustworthy "why"** — split every change into **volume vs mix vs rate**, by segment, written in plain language, with **numbers computed by code, never by the LLM**.

**The hook (cross-checked, still confirm in UPS's 8-K):** UPS reported U.S. volume −3.3% (15.6M/day) but U.S. revenue per piece +6.1% in Q3 2026. *How much of that RPP rise is real pricing and how much is just losing low-yield volume?* That is exactly what the tool answers.

**Recommended build:** one product — *"Volume & Revenue Copilot"* — with tabs **Forecast · Segments · RPP Radar · Briefing** (+ optional What-if).

**Teammates: start with [STATUS.md](STATUS.md)** (what's done, what's next, known issues) and [docs/07-five-ideas-ranked.md](docs/07-five-ideas-ranked.md) (the decision).

**Real schedule:** build 10:30–12:00 + lunch + 13:00–14:10 (≈3h20), **freeze 14:10**, pitch 3.5 min + 3.5 min Q&A from 15:00.

## Read in this order

| # | File | What's inside |
|---|---|---|
| 1 | [docs/01-challenge-breakdown.md](docs/01-challenge-breakdown.md) | What the brief really asks, requirement → demo mapping, definitions, unknowns |
| 2 | [docs/02-research-findings.md](docs/02-research-findings.md) | UPS context, forecasting methods, explanation techniques, pitch research — **with confidence levels and sources** |
| 3 | [docs/03-questions-for-ups.md](docs/03-questions-for-ups.md) | The 3 questions to ask UPS (+ backups, + questions for organizers) |
| 4 | [docs/04-solution-ideas.md](docs/04-solution-ideas.md) | 3 ideas, recommendation, architecture, scope guard, evidence to show |
| 5 | [docs/05-event-day-plan.md](docs/05-event-day-plan.md) | Tonight's checklist, roles, time budget with gates, vibe-coding rules + prompts |
| 6 | [docs/06-pitch-script.md](docs/06-pitch-script.md) | 3-minute script, slide list, jury Q&A, rehearsal checklist |
| 7 | [docs/07-five-ideas-ranked.md](docs/07-five-ideas-ranked.md) | **5 ideas compared and ranked** for the real schedule, industry/paper evidence, clock plan, data decision |

## Front-end prototype (`prototype/`)
A clickable design target built from the real engine output (simulated data). Open `prototype/index.html`; see `prototype/README.md`.

## Starter kit (`starter/`)

A tested, dependency-light head start (**numpy + pandas only**).

| File | Purpose |
|---|---|
| `synth_data.py` | **Synthetic** shipment data with planted stories (glide-down, SMB growth, peak, fuel shock, Ground Saver mix shift). *Not UPS data.* |
| `forecast.py` | Seasonal-naive + calendar regression, rolling-origin backtest (WAPE, bias), empirical prediction bands |
| `pvm.py` | Price-volume-mix revenue bridge and **RPP bridge** (rate + mix = ΔRPP, exact) |
| `changepoint.py` | Dependency-free mean-shift detector (swap for `ruptures` in production) |
| `attribution.py` | **Order-independent (Shapley) RPP + revenue attribution** (parts sum exactly) and Adtributor-style `rank_drivers` |
| `adapters.py` | Schema validation + Online Retail II → standard schema (untested on the real file) |
| `explain.py` | Facts JSON → LLM prompt → **number verifier** (rejects ungrounded numbers). LLM client is injected |
| `demo.py` | End-to-end offline demo; accepts a real CSV: `python -I starter/demo.py data.csv` |
| `test_starter.py`, `test_attribution.py` | 19 tests: bridge identities, pure-price / pure-mix, sign convention, antisymmetry, new cells, change-point recovery, guardrail, adapters |

```bash
python -I starter/demo.py                                        # run the pipeline on synthetic data
python -I -m unittest discover -s starter -p 'test_*.py'         # run tests
```

Expected CSV for real data: `date, segment, service, pieces, revenue` (daily). Adapt the loader if UPS's schema differs.

## Honest caveats

- **UPS figures are second-hand.** Primary sources (earnings release, 10-K) could not be opened from the research session; sources also conflict on Q3 revenue growth. **Verify before quoting.**
- **Synthetic-data results prove the machinery, not accuracy on UPS data.** (E.g. the calendar model's ~1.8% WAPE on synthetic data is circular.) Say so in the pitch.
- The simple change-point detector flagged **two small false positives** on the synthetic data. Tune it or use `ruptures`.
- Optional extras (`lightgbm`, `streamlit`, Chronos-2, etc.) are **not tested here** — smoke-test them before the event.
- Not seen: the Soapbox challenge page and the vibe-coding presentation. They may contain the judging rubric.

## Status

- [x] Research and strategy docs
- [x] Starter kit + tests
- [x] Five ideas researched (4 parallel agents), compared and ranked
- [ ] Confirm UPS headline numbers in the 8-K (cross-checked in search, not opened)
- [ ] Read Soapbox page + vibe-coding deck; note the rubric
- [ ] Test LLM key and optional installs
