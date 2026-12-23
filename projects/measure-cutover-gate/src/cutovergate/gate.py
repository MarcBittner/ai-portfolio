"""Compare the dbt output with the legacy job member by member and decide whether it may be promoted."""

from cutovergate.build import key

MEASURES = {
    "diabetes_test": ("Diabetes: blood sugar test done", "Quality measures squad"),
    "bp_control": ("Blood pressure under control", "Clinical data squad"),
    "breast_screen": ("Breast cancer screening done", "Claims squad"),
}
CAUSES = {
    "person_match": {
        "title": "Same patient counted as two people",
        "detail": "The clinic record and the health plan record are not joined, so results are lost.",
        "squad": "Clinical data squad",
        "action": "Apply the person matching fix",
    },
    "type_1_codes": {
        "title": "Type 1 diabetes codes left out",
        "detail": "The new model only picks up E11. The legacy job also picks up E10.",
        "squad": "Quality measures squad",
        "action": "Apply the diabetes code fix",
    },
    "reversed_claims": {
        "title": "Reversed claims no longer counted",
        "detail": "The legacy job credits screenings from claims that were later reversed. The new model is right.",
        "squad": "Claims squad",
        "action": "Sign off the difference with a written reason",
    },
}
MIN_REASON = 15


def _index(rows) -> dict:
    return {(measure, person): bool(met) for measure, person, met in rows}


def _diff(legacy: dict, new: dict) -> dict:
    return {k: (legacy.get(k), new.get(k)) for k in legacy.keys() | new.keys() if legacy.get(k) != new.get(k)}


def _rate(rows: dict, measure: str) -> dict:
    values = [met for (m, _), met in rows.items() if m == measure]
    met, total = sum(values), len(values)
    return {"met": met, "eligible": total, "rate": round(100 * met / total, 1) if total else 0.0}


def _describe(value) -> str:
    return "not eligible" if value is None else "met" if value else "not met"


def _cause(k, results, legacy, match_by_person, include_type_1) -> str:
    # A difference belongs to the first fix that would remove it; what no fix removes is the legacy fault.
    person = k[1]
    fixed = _index(results["variants"][key(True, True)]["rows"])
    if k[0] == "breast_screen" and person in results["reversed_claims"] and fixed.get(k) != legacy.get(k):
        return "reversed_claims"
    if not include_type_1:
        only_codes = _index(results["variants"][key(match_by_person, True)]["rows"])
        if only_codes.get(k) == legacy.get(k):
            return "type_1_codes"
    return "person_match"


def evaluate(results: dict, match_by_person: bool, include_type_1: bool, reason: str = "") -> dict:
    variant = results["variants"][key(match_by_person, include_type_1)]
    legacy, new = _index(results["legacy"]), _index(variant["rows"])
    accepted = len(reason.strip()) >= MIN_REASON
    differences = []
    for k, (old_value, new_value) in sorted(_diff(legacy, new).items()):
        cause = _cause(k, results, legacy, match_by_person, include_type_1)
        differences.append({
            "measure": k[0], "person_id": k[1], "legacy": _describe(old_value), "dbt": _describe(new_value),
            "cause": cause, "claim_id": results["reversed_claims"].get(k[1]) if cause == "reversed_claims" else None,
            "signed_off": cause == "reversed_claims" and accepted,
        })

    open_causes = sorted({d["cause"] for d in differences if not d["signed_off"]}, key=list(CAUSES).index)
    failed = [c for c in variant["checks"] if not c["passed"]]
    blockers = [
        {**CAUSES[c], "cause": c, "members": sum(d["cause"] == c for d in differences)} for c in open_causes
    ]
    measures = [
        {
            "id": m, "name": name, "squad": squad,
            "legacy": _rate(legacy, m), "dbt": _rate(new, m),
            "open": sum(d["measure"] == m and not d["signed_off"] for d in differences),
        }
        for m, (name, squad) in MEASURES.items()
    ]
    ready = not failed and not blockers
    return {
        "ready": ready, "measures": measures, "differences": differences, "blockers": blockers,
        "checks": variant["checks"], "update": leadership_update(measures, blockers, failed, reason if accepted else ""),
    }


def leadership_update(measures, blockers, failed, reason) -> str:
    clean = sum(m["open"] == 0 for m in measures)
    head = (
        "Ready for production. The legacy job can be retired after one more monthly run side by side."
        if not blockers and not failed
        else "Not ready for production. The legacy job stays on."
    )
    lines = [head, f"Measures matching or signed off: {clean} of {len(measures)}."]
    if failed:
        lines.append(f"Data tests failing: {len(failed)} ({', '.join(c['name'] for c in failed)}).")
    for b in blockers:
        lines.append(f"- {b['squad']}: {b['title'].lower()}, {b['members']} records. Next: {b['action'].lower()}.")
    if reason:
        lines.append(f"Signed off difference (reversed claims): {reason.strip()}")
    return "\n".join(lines)
