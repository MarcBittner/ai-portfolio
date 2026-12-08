"""Deterministic decisions: who may be contacted, how and when, and which settlement to offer."""

import math
from datetime import datetime, timedelta

from . import policy
from .accounts import NOW, Account

SEG_CHANNEL_SLOT_RATES = {
    "early": {"sms": (0.18, 0.22, 0.30), "email": (0.12, 0.15, 0.14), "call": (0.20, 0.16, 0.24)},
    "mid": {"sms": (0.15, 0.17, 0.26), "email": (0.08, 0.10, 0.09), "call": (0.14, 0.12, 0.31)},
    "late": {"sms": (0.09, 0.11, 0.15), "email": (0.04, 0.05, 0.05), "call": (0.07, 0.06, 0.11)},
}
HISTORY_N = 60


def history(segment: str, channel: str, slot: str) -> tuple[int, int]:
    p = SEG_CHANNEL_SLOT_RATES[segment][channel][list(policy.SLOTS).index(slot)]
    return round(p * HISTORY_N), HISTORY_N


def posterior_mean(segment: str, channel: str, slot: str) -> float:
    s, n = history(segment, channel, slot)
    return (1 + s) / (2 + n)


def _next_send(slot_hour: int, tz: int, now: datetime) -> datetime:
    local = now + timedelta(hours=tz)
    t = local.replace(hour=slot_hour, minute=0, second=0, microsecond=0)
    if t < local:
        t += timedelta(days=1)
    return t - timedelta(hours=tz)


def contact_decision(acct: Account, now: datetime = NOW) -> dict:
    local = now + timedelta(hours=acct.tz_offset)
    base = {
        "local_time": local.strftime("%a %H:%M"),
        "in_window": policy.WINDOW[0] <= local.hour < policy.WINDOW[1],
        "options": [],
    }
    if acct.cease:
        return {**base, "allowed": False, "action": "no_contact",
                "reason": "The consumer asked for all contact to stop; the only permitted messages are legally required notices."}
    if acct.disputed:
        return {**base, "allowed": False, "action": "validation_only",
                "reason": "The debt is disputed: collection pauses until a written verification of the debt is sent."}
    channels = [c for c in policy.CHANNELS if not (c == "call" and acct.calls_7d >= policy.CALL_CAP_7D)]
    blocked = [] if len(channels) == len(policy.CHANNELS) else [f"call: {acct.calls_7d} calls in 7 days, cap is {policy.CALL_CAP_7D}"]
    if acct.preferred_channel in channels:
        channels = [acct.preferred_channel]
        blocked.append(f"other channels: consumer prefers {acct.preferred_channel}")
    options = []
    for ch in channels:
        for slot, hour in policy.SLOTS.items():
            send = _next_send(hour, acct.tz_offset, now)
            options.append({
                "channel": ch, "slot": slot,
                "response_rate": round(posterior_mean(acct.segment, ch, slot), 3),
                "send_at_utc": send.strftime("%Y-%m-%d %H:%M"),
                "wait_hours": round((send - now).total_seconds() / 3600, 1),
            })
    options.sort(key=lambda o: (-o["response_rate"], o["wait_hours"]))
    best = options[0]
    return {**base, "allowed": True, "action": "contact", "best": best, "options": options[:5], "blocked": blocked,
            "reason": f"{best['channel']} in the {best['slot']} has the highest learned response rate "
                      f"({best['response_rate']:.0%}) for {acct.segment}-stage accounts; "
                      f"it is sent at the next allowed local time."}


def _pv(n: int) -> float:
    return (1 + policy.MONTHLY_DECAY) ** (-n / 2)


def settlement_candidates(acct: Account) -> list[dict]:
    out = []
    for f in policy.LUMP_FACTORS:
        total = round(acct.balance * f, 2)
        stretch = total / acct.liquid if acct.liquid > 0 else 99.0
        p = 1 / (1 + math.exp(5 * (stretch - 0.8)))
        out.append(_cand("lump", 1, f, total, total, p, acct))
    terms = dict(policy.PLAN_TERMS)
    if acct.hardship:
        terms[policy.HARDSHIP_PLAN[0]] = policy.HARDSHIP_PLAN[1]
    for n, f in terms.items():
        total = round(acct.balance * f, 2)
        monthly = round(total / n, 2)
        burden = monthly / acct.capacity if acct.capacity else 99.0
        p = 1 / (1 + math.exp(6 * (burden - policy.AFFORDABLE_SHARE)))
        out.append(_cand("plan", n, f, total, monthly, p, acct))
    def eligible(c: dict) -> bool:
        return c["accept_p"] >= policy.MIN_ACCEPT_P and (c["kind"] == "lump" or c["monthly"] >= policy.MIN_MONTHLY)

    ranked = sorted((c for c in out if eligible(c)), key=lambda c: -c["expected_recovery"])
    rejected = [c for c in out if c not in ranked]
    for c in rejected:
        c["rejected"] = "acceptance chance below 8%" if c["accept_p"] < policy.MIN_ACCEPT_P else "under the $25 monthly minimum"
    return ranked + rejected


def _cand(kind: str, n: int, factor: float, total: float, monthly: float, p: float, acct: Account) -> dict:
    floor = policy.LUMP_FLOOR if kind == "lump" else policy.PLAN_FLOOR
    review = acct.hardship and factor < 0.9 or acct.balance >= policy.REVIEW_BALANCE and factor < 0.9
    return {
        "kind": kind, "months": n, "factor": factor, "total": total, "monthly": monthly,
        "discount_pct": round((1 - factor) * 100), "within_floor": factor >= floor,
        "accept_p": round(p, 3), "expected_recovery": round(p * total * _pv(n if kind == "plan" else 0), 2),
        "needs_review": bool(review),
    }


def offer_label(c: dict) -> str:
    if c["kind"] == "lump":
        return f"${c['total']:,.2f} paid once"
    return f"${c['monthly']:,.2f} a month for {c['months']} months (${c['total']:,.2f} in total)"
