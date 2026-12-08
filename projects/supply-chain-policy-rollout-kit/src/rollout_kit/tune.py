"""Alert tuning: every (repo, package, rule) hit is an alert; the tuner routes each to
page / ticket / digest / suppressed. Quality is scored against truth.py."""
from __future__ import annotations

from rollout_kit.data import ALLOWLIST
from rollout_kit.scan import REASON, scan_fleet
from rollout_kit.truth import ACTIONABLE

KEEP_IN_DEV = {"typosquat", "install_net"}
CVE_RULES = {"critical_cve", "high_cve", "medium_cve"}


def alerts(rules: list[dict]) -> list[dict]:
    out = []
    for rep in scan_fleet(rules):
        for r in rep["rows"]:
            for h in r["hits"]:
                action = next(x["action"] for x in rules if x["id"] == h)
                out.append({"key": f"{rep['repo']}/{r['name']}/{h}", "repo": rep["repo"],
                            "pkg": r["name"], "rule": h, "action": action, "dev": r["dev"],
                            "transitive": r["transitive"], "facts": r["facts"],
                            "why": REASON.get(h, "a customer rule matched")})
    return out


def route(a: dict) -> tuple[str, str]:
    for e in ALLOWLIST:
        if e["pkg"] == a["pkg"] and e["rule"] == a["rule"] and e["repo"] == a["repo"]:
            return "suppressed", f"customer exception by {e['by']}: {e['why']}"
    if a["dev"] and a["rule"] not in KEEP_IN_DEV:
        return "suppressed", "dev-only dependency; it never ships"
    custom = a["rule"] not in REASON
    if a["action"] == "block":
        return "page", "block-class rule"
    if custom:
        return "ticket", "customer-defined rule"
    if a["rule"] in CVE_RULES:
        if any(c["reachable"] for c in a["facts"]["advisories"]):
            return "ticket", "advisory is reachable from code"
        return "digest", "advisory not reachable from code"
    if a["rule"] == "fresh_maintainer":
        return "ticket", "maintainer change on a shipped dependency"
    return "digest", "hygiene finding"


def tuned(rules: list[dict]) -> list[dict]:
    out = []
    for a in alerts(rules):
        bucket, why = route(a)
        out.append({**a, "bucket": bucket, "route_why": why,
                    "actionable": f"{a['repo']}/{a['pkg']}" in ACTIONABLE})
    return out


def score(rows: list[dict]) -> dict:
    """Precision/recall over packages that need a human (a page or ticket on any of their
    alerts) against the hand-labelled outcomes, next to the untuned baseline where every
    alert interrupts someone."""
    truth = set(ACTIONABLE)

    def pkgs(sel):
        return {f"{r['repo']}/{r['pkg']}" for r in sel}

    def pr(sel_rows):
        sel = pkgs(sel_rows)
        tp = len(sel & truth)
        return {"alerts": len(sel_rows), "packages": len(sel), "true_hits": tp,
                "precision": round(tp / len(sel), 3) if sel else 1.0,
                "recall": round(tp / len(truth), 3)}
    attn = [r for r in rows if r["bucket"] in ("page", "ticket")]
    base, tun = pr(rows), pr(attn)
    return {"baseline": base, "tuned": tun, "actionable_total": len(truth),
            "missed": sorted(truth - pkgs(attn)), "false_attention": sorted(pkgs(attn) - truth),
            "noise_cut": round(1 - len(attn) / len(rows), 3) if rows else 0.0,
            "buckets": {b: sum(1 for r in rows if r["bucket"] == b)
                        for b in ("page", "ticket", "digest", "suppressed")}}
