"""Grounded explanation layer.

Pattern (the one the research agrees on): deterministic code computes every number ->
facts JSON -> LLM writes narrative + recommendations from ONLY those facts -> verifier
rejects any number in the narrative that is not in the facts.

`llm_call` is injected: plug in Azure OpenAI / Claude / anything. Without it we just return
the prompt, so the demo works offline.
"""
from __future__ import annotations

import json
import re
from typing import Callable, Optional

SYSTEM_PROMPT = """You are a network-planning analyst assistant for a parcel carrier.
Rules:
1. Use ONLY the numbers in FACTS. Never compute, estimate or invent a number.
2. Separate (a) WHAT changed, (b) WHY (rate vs mix vs volume; which segment/service), (c) SO WHAT.
3. Give 3 recommendations, each tagged Operations / Finance / Marketing, each citing a fact.
4. State confidence (high/medium/low) and what data would change your mind. Say 'unknown' if FACTS is silent.
5. Max 180 words. Plain language for an executive."""


def build_facts(forecast_summary: dict, bridge: dict, rpp_flags: list[dict], changepoints: list[dict]) -> dict:
    d = bridge["detail"].reset_index()
    top = d.head(4)
    return {
        "forecast": forecast_summary,
        "volume_change_pct": round(bridge["volume"]["chg_pct"], 1),
        "rpp": {k: round(v, 3) for k, v in bridge["rpp_bridge"].items()},
        "revenue_bridge_usd_m": {k: round(v / 1e6, 1) for k, v in bridge["revenue_bridge"].items()},
        "top_cells": top.round(2).to_dict(orient="records"),
        "rpp_flags": rpp_flags,
        "changepoints": [
            {"date": str(c["date"].date()), "change_pct": round(c["change_pct"], 1)} for c in changepoints
        ],
    }


def build_prompt(facts: dict) -> str:
    return f"{SYSTEM_PROMPT}\n\nFACTS:\n{json.dumps(facts, indent=2, default=str)}"


def _numbers(text: str) -> list[float]:
    return [float(x.replace(",", "")) for x in re.findall(r"-?\d[\d,]*\.?\d*", text)]


def verify_numbers(narrative: str, facts: dict, tol=0.06) -> list[float]:
    """Return numbers in the narrative that cannot be traced to FACTS (empty list = pass)."""
    pool = _numbers(json.dumps(facts, default=str))
    pool += [abs(p) for p in pool]
    bad = []
    for n in _numbers(narrative):
        if n in (1, 2, 3, 4):  # list markers / '3 recommendations'
            continue
        if not any(abs(n - p) <= tol * max(abs(p), 1.0) for p in pool):
            bad.append(n)
    return bad


def explain(facts: dict, llm_call: Optional[Callable[[str], str]] = None) -> dict:
    prompt = build_prompt(facts)
    if llm_call is None:
        return {"prompt": prompt, "narrative": None, "ungrounded_numbers": []}
    text = llm_call(prompt)
    return {"prompt": prompt, "narrative": text, "ungrounded_numbers": verify_numbers(text, facts)}
