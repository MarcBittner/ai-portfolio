"""Enforcement proposals. Code picks the action and the scope; a human approves; nothing runs outside this simulation."""

import itertools

from botdetect import detect, model, service
from botdetect.gen import ABUSIVE

ACTIONS = {
    "fake_account_wave": ("suspend until email is re-verified", "challenge at next login"),
    "metric_inflation": ("exclude downloads from public counters and cap at 20 per hour", "challenge at next download"),
    "coordinated_activity": ("exclude likes from trending and rate-limit writes", "challenge at next like"),
    "model_only": ("challenge at next login", "challenge at next login"),
    "scraper": ("rate-limit to 30 requests per minute", "proof-of-work challenge on listing pages"),
}
MAX_BLAST = 100
_ids = itertools.count(1)


def propose(n: int, cid: str) -> tuple[dict | None, str]:
    cs = service.case(n, cid)
    if cs is None:
        return None, "unknown case"
    if cs["status"] == "rejected":
        return None, "analyst rejected this case; no action"
    c = service.campaign(n)
    res = c.run()
    hard_a, soft_a = ACTIONS[cs["kind"]]
    hard, soft, skipped = [], [], []
    for m in cs["members"]:
        if m in res.exempt:
            skipped.append(m)
            continue
        strong = len(c.incident.get(m, ())) >= 2 or res.scores[m] >= detect.ANOMALY_THRESHOLD or cs["kind"] == "scraper"
        (hard if strong else soft).append(m)
    rows = c.traffic.rows

    def legit(ids: list[str]) -> int:
        return sum(1 for m in ids if rows[m]["truth"] not in ABUSIVE)

    g = {
        "exempt_removed": len(skipped),
        "blast_radius": len(hard) + len(soft),
        "second_approver_needed": len(hard) + len(soft) > MAX_BLAST,
        "rule": "an account gets the hard action only with two independent kinds of evidence or an anomalous volume; everything else gets a challenge a real user can pass",
    }
    p = {
        "id": f"P{next(_ids)}", "campaign": n, "case": cid, "kind": cs["kind"], "status": "pending",
        "hard": {"action": hard_a, "accounts": len(hard)}, "soft": {"action": soft_a, "accounts": len(soft)}, "guard": g,
        "shadow": {
            "label": "synthetic ground truth, not available in production",
            "legit_hit_hard": legit(hard), "legit_hit_soft": legit(soft), "abusive_hit": len(hard) + len(soft) - legit(hard) - legit(soft),
        },
        "hard_ids": hard, "soft_ids": soft,
    }
    service.PROPOSALS[p["id"]] = p
    service.log("proposed", id=p["id"], case=cid, hard=len(hard), soft=len(soft))
    return p, ""


def decide(pid: str, approve: bool) -> tuple[dict | None, str]:
    p = service.PROPOSALS.get(pid)
    if p is None:
        return None, "unknown proposal"
    if p["status"] != "pending":
        return None, f"already {p['status']}"
    if approve and p["guard"]["second_approver_needed"]:
        return None, "blast radius over 100 accounts: needs a second approver"
    p["status"] = "applied (simulated)" if approve else "declined"
    service.log(p["status"], id=pid, case=p["case"], hard=p["hard"]["accounts"], soft=p["soft"]["accounts"])
    return p, ""


def public(p: dict) -> dict:
    return {k: v for k, v in p.items() if k not in ("hard_ids", "soft_ids")}


def gateway_configured() -> bool:
    return bool(model.gateway_url())
