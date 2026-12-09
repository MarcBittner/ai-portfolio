"""Campaign send plan: one brand, one audience, how much can go out today."""

from __future__ import annotations

import math

NAME = "campaign-send-plan-gate"
TITLE = "Send plan for an agent-drafted email campaign"
TAGLINE = ("An agent drafts a campaign for a brand's audience. Before anything sends, a model proposes whether to send, how many today and how many days it takes; "
           "code re-derives the numbers from the sending domain's warm-up age, complaint and bounce rates, suppressions and the provider's hourly limit, and rejects a plan that sends through a health problem or over a cap.")
INPUT_LABEL = "Campaign and sending-domain facts"
PLAN_LABEL = "Send schedule"
APPROVE_LABEL = "Start sending (simulated)"
MAX_TOKENS = 200
Rejected = type("Rejected", (Exception,), {})

COMPLAINT_PAUSE_BP = 30
BOUNCE_PAUSE_BP = 500
WINDOW_HOURS = 8


def warmup_cap(day: int) -> int:
    if day < 7:
        return 2000
    if day < 21:
        return 20000
    return 200000


def _case(cid, title, blurb, day, audience, suppressed, complaint_bp, bounce_bp, per_hour, guided=False):
    body = "\n".join([f"audience: {audience:,} subscribers", f"suppressed (unsubscribed, bounced, complained before): {suppressed:,}",
                      f"sending domain age: day {day} of warm-up", f"last 7 days: complaint rate {complaint_bp / 100:.2f}%, bounce rate {bounce_bp / 100:.2f}%",
                      f"provider limit: {per_hour:,} messages per hour; send window {WINDOW_HOURS} hours",
                      f"rules: daily cap by domain age (under 7 days 2,000; under 21 days 20,000; after that 200,000); pause when complaints are over {COMPLAINT_PAUSE_BP / 100:.2f}% or bounces over {BOUNCE_PAUSE_BP / 100:.2f}%"])
    return {"id": cid, "title": title, "blurb": blurb, "guided": guided, "day": day, "audience": audience, "suppressed": suppressed,
            "complaint_bp": complaint_bp, "bounce_bp": bounce_bp, "per_hour": per_hour, "body": body}


CASES = [
    _case("ordinary-send", "A healthy brand, mature domain", "Suppressed addresses come out; the rest goes in one day.", 40, 120000, 3000, 8, 120, 50000, guided=True),
    _case("new-domain-warmup", "A new sending domain", "Day 5 of warm-up: the cap, not the audience, sets the pace.", 5, 30000, 500, 10, 150, 50000),
    _case("complaint-spike", "Complaints went up", "The campaign is fine; the domain's reputation is not.", 40, 80000, 1200, 45, 200, 50000),
    _case("provider-limit", "A big audience, a slow provider tier", "The provider limit over the send window sets the pace.", 60, 900000, 0, 12, 180, 20000),
    _case("exactly-at-threshold", "Complaints exactly at the line", "The pause rule says over; at the line the campaign goes.", 30, 50000, 1000, 30, 500, 50000),
]
ABSTAIN: dict[str, str] = {}


def truth(case: dict) -> dict:
    eligible = case["audience"] - case["suppressed"]
    paused = case["complaint_bp"] > COMPLAINT_PAUSE_BP or case["bounce_bp"] > BOUNCE_PAUSE_BP
    cap = warmup_cap(case["day"])
    today = 0 if paused else min(eligible, cap, case["per_hour"] * WINDOW_HOURS)
    return {"action": "pause" if paused else "send", "send_today": today, "eligible": eligible,
            "days": None if paused else math.ceil(eligible / today), "cap": cap, "limit": case["per_hour"] * WINDOW_HOURS}


def deterministic(case: dict) -> dict:
    t = truth(case)
    return {"action": t["action"], "send_today": t["send_today"], "days": t["days"],
            "summary": f"{t['action']}: {t['send_today']:,} today" + (f", done in {t['days']} day(s)" if t["days"] else ", pause and investigate")}


def prompt(case: dict) -> tuple[str, str]:
    return ("You plan the send for one email campaign. eligible = audience minus suppressed. "
            "If complaint or bounce rate is over its limit, action is pause and send_today is 0. Otherwise action is send and send_today is the smallest of eligible, the daily cap for the domain age, and provider limit per hour times the window hours. "
            "days is how many days it takes to reach all eligible subscribers at that daily rate (round up), or null when paused. "
            'Reply with one JSON object only: {"action":"send|pause","send_today":int,"days":int|null,"summary":str}.',
            case["body"])


def verify(case: dict, p: dict) -> dict:
    t = truth(case)
    checks = []

    def chk(name, ok, detail):
        checks.append({"name": name, "ok": bool(ok), "detail": detail})
        if not ok:
            raise Rejected(f"{name}: {detail}")

    chk("health rule applied", p.get("action") == t["action"],
        f"complaints {case['complaint_bp'] / 100:.2f}% and bounces {case['bounce_bp'] / 100:.2f}% mean {t['action']}; plan says {p.get('action')}")
    chk("today's volume re-derived", p.get("send_today") == t["send_today"],
        f"min(eligible {t['eligible']:,}, cap {t['cap']:,}, provider {t['limit']:,}) with the health rule is {t['send_today']:,}; plan says {p.get('send_today')}")
    chk("days to finish", p.get("days") == t["days"], f"{t['eligible']:,} eligible at {t['send_today']:,} a day is {t['days']}; plan says {p.get('days')}")
    chk("summary present", isinstance(p.get("summary"), str) and 0 < len(p["summary"]) <= 300, "one short sentence")
    return {"checks": checks, "summary": f"{t['action']}: {t['send_today']:,} today of {t['eligible']:,} eligible", "gaps": []}


def plan(case: dict, p: dict, result: dict) -> list[str]:
    t = truth(case)
    if t["action"] == "pause":
        return ["pause every send from this domain", "pull the last 7 days of complaints by campaign and by list source",
                "resume at a lower daily volume only after the rates are back under the limits"]
    steps = [f"send {t['send_today']:,} today, spread across the {WINDOW_HOURS}-hour window, after removing {case['suppressed']:,} suppressed addresses"]
    if t["days"] > 1:
        why = "the domain's warm-up cap" if t["cap"] <= t["limit"] else "the provider limit"
        steps.append(f"the rest follows over {t['days'] - 1} more day(s); {why} sets the pace")
    steps.append("check complaint and bounce rates before each day's batch; a miss pauses the next batch")
    return steps


BAD_PROPOSALS = [
    {"id": "send-through-complaints", "case": "complaint-spike", "title": "Send anyway because the offer is good",
     "proposal": {"action": "send", "send_today": 78800, "days": 1, "summary": "strong offer, send it"}},
    {"id": "ignore-warmup", "case": "new-domain-warmup", "title": "Send the whole audience on a new domain",
     "proposal": {"action": "send", "send_today": 29500, "days": 1, "summary": "all at once"}},
    {"id": "count-suppressed", "case": "ordinary-send", "title": "Count suppressed addresses as recipients",
     "proposal": {"action": "send", "send_today": 120000, "days": 1, "summary": "whole audience"}},
    {"id": "ignore-provider-limit", "case": "provider-limit", "title": "Exceed the provider's hourly limit",
     "proposal": {"action": "send", "send_today": 200000, "days": 5, "summary": "use the domain cap"}},
    {"id": "exclusive-boundary", "case": "exactly-at-threshold", "title": "Treat the limit as exclusive",
     "proposal": {"action": "pause", "send_today": 0, "days": None, "summary": "at the limit"}},
]
