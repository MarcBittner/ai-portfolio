"""The draw decision. Pure code: every figure is integer cents and every verdict is a rule."""

from datetime import date

from .data import RETAINAGE_PCT, STALE_DAYS, TOLERANCE_PTS

CHECKS = ["OVERCLAIM", "NO_EVIDENCE", "REGRESSION", "UNRESOLVED", "STALE_INSPECTION", "LIEN_WAIVER"]
BLOCKING = {"STALE_INSPECTION", "LIEN_WAIVER"}


def pct_cents(scheduled: int, pct: int) -> int:
    return scheduled * pct // 100


def verify(loan: dict, claimed: dict[str, int], extraction: dict[str, dict], request_date: str,
           inspected: str | None, lien_signed: bool, disabled: frozenset[str] = frozenset()) -> dict:
    findings = []

    def add(check: str, where: str, message: str):
        if check not in disabled:
            findings.append({"check": check, "severity": "block" if check in BLOCKING else "warn", "where": where, "message": message})

    rows = []
    for line in loan["lines"]:
        lid, prior, sched = line["id"], line["prior_pct"], line["scheduled"]
        claim = claimed.get(lid, prior)
        ex = extraction.get(lid, {"evidence": [], "verified": None})
        verified = ex["verified"]
        status = "OK"
        if claim < prior:
            add("REGRESSION", lid, f"{line['name']}: claimed {claim}% is below the {prior}% already drawn")
            eff, status = prior, "HELD"
        elif claim == prior:
            eff = prior
        elif verified is None:
            unresolved = any(e["pct"] is None for e in ex["evidence"])
            if unresolved:
                add("UNRESOLVED", lid, f"{line['name']}: wording in the report could not be turned into a percent; needs a person")
            else:
                add("NO_EVIDENCE", lid, f"{line['name']}: claims {claim}% but the field report does not mention it")
            eff, status = prior, "HELD"
        else:
            eff = min(claim, verified)
            if claim - verified > TOLERANCE_PTS:
                add("OVERCLAIM", lid, f"{line['name']}: claims {claim}% but the report supports {verified}%")
                status = "REDUCED"
            eff = max(prior, eff)
        requested = max(0, pct_cents(sched, claim) - pct_cents(sched, prior))
        approved = pct_cents(sched, eff) - pct_cents(sched, prior)
        if "OVERCLAIM" in disabled and verified is not None and claim > prior:
            approved, status = requested, "OK"
        rows.append({
            "id": lid, "name": line["name"], "scheduled": sched, "prior_pct": prior, "claimed_pct": claim,
            "verified_pct": verified, "approved_pct": eff, "requested": requested, "approved": approved,
            "status": status, "evidence": ex["evidence"],
        })

    if inspected is None:
        add("STALE_INSPECTION", "report", "the report has no inspection date")
    else:
        age = (date.fromisoformat(request_date) - date.fromisoformat(inspected)).days
        if age > STALE_DAYS:
            add("STALE_INSPECTION", "report", f"inspection is {age} days older than the request (limit {STALE_DAYS})")
    if not lien_signed:
        add("LIEN_WAIVER", "request", "no signed lien waiver from the previous draw")

    requested = sum(r["requested"] for r in rows)
    approved = sum(r["approved"] for r in rows)
    retained = approved * RETAINAGE_PCT // 100
    decision = "HOLD" if any(f["severity"] == "block" for f in findings) else (
        "PARTIAL" if findings else "APPROVE")
    return {
        "decision": decision, "findings": findings, "lines": rows,
        "figures": {"requested": requested, "approved": approved, "retainage": retained,
                    "net_release": approved - retained, "withheld": requested - approved,
                    "requested_net": requested - requested * RETAINAGE_PCT // 100},
    }
