"""Release posture for a cloud service from its SLO, its unplanned downtime and the remaining error budget."""

from __future__ import annotations

NAME = "cloud-error-budget-release-desk"
TITLE = "Cloud service error budget release desk"
TAGLINE = "A multi-tenant cloud service has an SLO and a month of incidents. A model proposes the error budget, what the unplanned incidents consumed and whether releases ship, slow or freeze; code recomputes the budget in seconds and applies the policy."
INPUT_LABEL = "Service SLO and this window's incidents"
PLAN_LABEL = "Platform and delivery steps"
APPROVE_LABEL = "Set the release posture (simulated)"
MAX_TOKENS = 220
Rejected = type("Rejected", (Exception,), {})
PPM = 1_000_000


def _i(i, minutes, planned=False, what=""):
    return {"id": i, "minutes": minutes, "planned": planned, "what": what}


def _case(cid, title, blurb, slo, days, incs, guided=False):
    lines = [f"{x['id']}  {x['minutes']:>3} min  {'planned maintenance' if x['planned'] else 'unplanned outage':20} {x['what']}" for x in incs]
    lines.append(f"SLO {slo / 10_000:.2f}% over {days} days. policy: planned maintenance does not count; ship if more than 50% of the budget remains, slow rollout if 0-50% remains, freeze if the budget is spent.")
    return {"id": cid, "title": title, "blurb": blurb, "guided": guided, "slo_ppm": slo, "days": days, "incs": incs, "body": "\n".join(lines)}


CASES = [
    _case("document-api", "Document API, 99.9% month", "The contract document API had three incidents and one maintenance window.", 999_000, 30,
          [_i("i1", 14, what="cache node failover"), _i("i2", 30, True, "database minor upgrade"), _i("i3", 22, what="bad config push"), _i("i4", 9, what="certificate expiry")], guided=True),
    _case("signing-service", "Signing service, 99.95% month", "A tighter target and two outages spend the budget.", 999_500, 30,
          [_i("s1", 17, what="queue backlog"), _i("s2", 12, what="region dependency")]),
    _case("search-index", "Search index, quiet month", "One short incident against a loose target.", 995_000, 30,
          [_i("x1", 6, what="reindex stall")]),
    _case("all-planned", "Only maintenance", "Every minute was announced maintenance.", 999_000, 30,
          [_i("m1", 40, True, "storage migration"), _i("m2", 25, True, "tls rotation")]),
]
ABSTAIN = {"all-planned": "no unplanned downtime; releases ship as usual"}


def budget_seconds(case: dict) -> int:
    return case["days"] * 86_400 * (PPM - case["slo_ppm"]) // PPM


def truth(case: dict) -> dict:
    b = budget_seconds(case)
    used = sum(x["minutes"] * 60 for x in case["incs"] if not x["planned"])
    rem = (b - used) * 100 // b
    action = "freeze" if used >= b else "slow" if rem <= 50 else "ship"
    return {"budget_seconds": b, "consumed_seconds": used, "remaining_pct": rem, "action": action}


def deterministic(case: dict) -> dict | None:
    t = truth(case)
    return None if t["consumed_seconds"] == 0 else t


def prompt(case: dict) -> tuple[str, str]:
    return ("You are the release owner for a cloud service. Reply with one JSON object only: "
            '{"budget_seconds":int (days*86400*(1-SLO), rounded down),"consumed_seconds":int (unplanned minutes * 60),"remaining_pct":int ((budget-consumed)*100/budget rounded down, negative if overspent),'
            '"action":"ship"|"slow"|"freeze"}. Apply the policy in the data exactly.', case["body"])


def verify(case: dict, p: dict) -> dict:
    t = truth(case)
    checks = []

    def chk(name, ok, detail):
        checks.append({"name": name, "ok": bool(ok), "detail": detail})
        if not ok:
            raise Rejected(f"{name}: {detail}")

    chk("error budget", p.get("budget_seconds") == t["budget_seconds"], f"{case['days']} days at {case['slo_ppm'] / 10_000:.2f}% leaves {t['budget_seconds']} s; proposal says {p.get('budget_seconds')}")
    chk("unplanned downtime counted", p.get("consumed_seconds") == t["consumed_seconds"], f"unplanned incidents total {t['consumed_seconds']} s (planned maintenance excluded); proposal says {p.get('consumed_seconds')}")
    chk("remaining budget", p.get("remaining_pct") == t["remaining_pct"], f"({t['budget_seconds']} - {t['consumed_seconds']}) * 100 / {t['budget_seconds']} = {t['remaining_pct']}%; proposal says {p.get('remaining_pct')}")
    chk("release posture", p.get("action") == t["action"], f"{t['remaining_pct']}% remaining gives {t['action']}; proposal says {p.get('action')}")
    return {"checks": checks, "summary": f"{t['action']}: {t['remaining_pct']}% of the {t['budget_seconds'] // 60} minute budget remains"}


def plan(case: dict, p: dict, result: dict) -> list[str]:
    s = {"freeze": ["freeze feature releases for this service until the window rolls; only reliability fixes ship",
                    "write the postmortem for the largest unplanned incident and assign the fix to the owning team"],
         "slow": ["ship behind feature flags with a canary hold; roll back on the first error-rate alert",
                  "add the missing alert for the largest unplanned incident before the next release"],
         "ship": ["releases ship as normal; keep the burn-rate alert on the budget"]}[p["action"]]
    s.append("publish the remaining budget on the service dashboard so product and platform plan against the same number")
    return s


BAD_PROPOSALS = [
    {"id": "count-maintenance", "case": "document-api", "title": "Counts the planned maintenance window",
     "proposal": {"budget_seconds": 2592, "consumed_seconds": 4500, "remaining_pct": -74, "action": "freeze"}},
    {"id": "wrong-budget", "case": "document-api", "title": "Budget from a 99.99 percent target",
     "proposal": {"budget_seconds": 259, "consumed_seconds": 2700, "remaining_pct": -942, "action": "freeze"}},
    {"id": "wrong-posture", "case": "document-api", "title": "Ships although the budget is spent",
     "proposal": {"budget_seconds": 2592, "consumed_seconds": 2700, "remaining_pct": -5, "action": "ship"}},
    {"id": "no-freeze", "case": "signing-service", "title": "Slows when the budget is already spent",
     "proposal": {"budget_seconds": 1296, "consumed_seconds": 1740, "remaining_pct": -35, "action": "slow"}},
    {"id": "freeze-quiet", "case": "search-index", "title": "Freezes after one short incident",
     "proposal": {"budget_seconds": 12960, "consumed_seconds": 360, "remaining_pct": 97, "action": "freeze"}},
]

README = {
    "blurb": "A cloud platform team turns reliability into a release decision. This page takes one multi-tenant service's SLO and a month of incidents, planned maintenance included. A model proposes the error budget, how much the unplanned downtime consumed, what remains and whether releases ship, slow down or freeze. Code recomputes the budget in seconds from the SLO and the window, excludes planned maintenance, applies the posture policy, and rejects any proposal that disagrees. Setting the posture is simulated.",
    "try": [
        "**Document API.** Press \"Run it\": the 30-minute database upgrade is planned and excluded; three unplanned outages (45 minutes) exceed the 43-minute budget: freeze.",
        "**Signing service.** A tighter target and two outages: the budget is spent, freeze.",
        "**Search index.** One short incident against a loose target: ship.",
        "**Only maintenance.** Nothing unplanned, so no change.",
        "**Bad proposals.** Five wrong postures (maintenance counted, wrong budget, ship on a spent budget, slow when frozen, freeze on a quiet month). Each is rejected with the reason.",
    ],
    "why": [
        "An error budget turns reliability and delivery speed into one number that engineering, product and leadership can all read.",
        "The posture is policy, so code decides it; the model supplies the explanation and the next steps.",
        "Every plan step ties a platform action (alert, flag, postmortem) to the budget it protects.",
    ],
    "tech": [
        "**Budget:** days x 86400 x (1,000,000 - SLO ppm) / 1,000,000 seconds, rounded down.",
        "**Posture:** freeze if consumed >= budget; slow if 50 percent or less remains; otherwise ship.",
        "**Verifier:** budget, consumed seconds, remaining percent and action equal the recomputed values.",
    ],
}
