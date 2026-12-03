"""Department briefings (Operations, Engineering, Finance, Marketing) written from a FACTS dict, then number-checked.

Every number in a brief must exist in `facts` (checked with explain.verify_numbers). Here the text is a template;
an LLM can replace `build_briefs` as long as it keeps the same check. Customer IDs contain digits (C-01); they are
stripped before the check because they are labels, not quantities.
"""
from __future__ import annotations

import re

CUR = "JPY "
from explain import _numbers, verify_numbers


def build_briefs(f: dict) -> dict:
    ops = (
        f"Plan for about {f['fc_ppd']:,.0f} pieces per day on average in {f['fc_year']} ({f['fc_vs_last_pct']:+.1f}% vs the last {f['window_months']} months), "
        f"peaking in {f['peak_month']} at about {f['peak_ppd']:,.0f} per day. In the last {f['window_months']} months {f['top_grower']} added {f['top_grower_ppd']:,.0f} pieces per day and "
        f"{f['top_decliner']} lost {abs(f['top_decliner_ppd']):,.0f}. Existing customers only: new customers are not in this number."
    )
    eng = (
        f"Level 1 (highest priority) now carries {f['l1_share1']:.0f}% of pieces, down from {f['l1_share0']:.0f}% a year earlier. "
        f"{f['top_switcher']} moved about {f['top_switcher_moved']:,.0f} pieces per day toward lower priority, so check priority-lane capacity. "
        f"The top 10 customers carry {f['top10_share']:.0f}% of volume."
    )
    fin = (
        f"Forecast revenue for {f['fc_year']} is {CUR}{f['fc_rev_m']:,.0f}M ({f['fc_rev_vs_last_pct']:+.1f}% vs the last {f['window_months']} months) if prices stay at today's level. "
        f"Service-level switching cost about {CUR}{abs(f['switch_total_month_k']):,.0f}k per month; {f['top_switcher']} alone is {CUR}{abs(f['top_switcher_month_k']):,.0f}k. "
        f"Risk: forecast error is {f['wape_total']:.1f}% for the total but {f['wape_customer']:.1f}% per customer, so watch named customers."
    )
    mkt = (
        f"Growing: {f['top_grower']} ({f['top_grower_ppd']:+,.0f} pieces per day) and {f['second_grower']} ({f['second_grower_ppd']:+,.0f}). "
        f"Declining: {f['top_decliner']} ({f['top_decliner_ppd']:+,.0f}). "
        f"{f['trap_customer']} is up {f['trap_pct']:.0f}% but only {f['trap_ppd']:,.0f} pieces per day, so do not chase it."
    )
    return {"Operations": ops, "Engineering": eng, "Finance": fin, "Marketing": mkt}


def check_briefs(briefs: dict, facts: dict) -> dict:
    text = " ".join(briefs.values())
    text = re.sub(r"C-\d+", "CUST", text)  # customer IDs are labels
    bad = verify_numbers(text, facts)
    return {"numbers_checked": len(_numbers(text)), "ungrounded": bad}
