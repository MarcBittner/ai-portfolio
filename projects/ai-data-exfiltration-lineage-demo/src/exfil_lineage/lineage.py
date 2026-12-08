"""Lineage engine: propagate source labels along the hop chain, then decide."""

from . import policy
from .classify import classify, top_level
from .data import DESTINATIONS, IN_SCOPE_GROUPS, SOURCES

_CLEARS_ALL = {"publish"}
_CLEARS_PII = {"redact"}
_PII = {"customer-pii", "secrets"}


def source_labels(source_id: str | None) -> set[str]:
    if source_id is None:
        return set()
    src = SOURCES[source_id]
    return set() if src["synthetic"] else classify(src["sample"])


def propagate(source_id: str | None, hops: list[dict]) -> tuple[set[str], list[dict]]:
    labels = source_labels(source_id)
    if source_id is None:
        return labels, [{"step": "no known source", "labels": [], "event": "no lineage observed"}]
    trail = [{"step": SOURCES[source_id]["name"], "labels": sorted(labels), "event": "tagged at rest"}]
    for hop in hops:
        before = set(labels)
        if hop["kind"] in _CLEARS_ALL and hop.get("approved"):
            labels = set()
        elif hop["kind"] in _CLEARS_PII and hop.get("approved"):
            labels -= _PII
        trail.append(
            {
                "step": f"{hop['kind']}: {hop['where']}",
                "labels": sorted(labels),
                "event": "labels cleared by approved step" if labels != before else "labels carried",
            }
        )
    return labels, trail


def in_scope(device_group: str) -> bool:
    return device_group in IN_SCOPE_GROUPS


def evaluate(case: dict, mode: str = "enforce") -> dict:
    dest_name, dest_class = DESTINATIONS[case["destination"]]
    if not in_scope(case["device_group"]):
        return {
            "decision": "out_of_scope", "enforced": "not evaluated", "labels": [], "trail": [],
            "reason": f"Device group '{case['device_group']}' is outside the proof-of-concept scope; "
            "no agent policy applies and nothing is evaluated.",
            "products": [], "destination": {"name": dest_name, "class": dest_class},
        }
    lineage_labels, trail = propagate(case["source"], case["hops"])
    content_labels = classify(case["content"])
    synthetic_only = _synthetic(case)
    labels = lineage_labels | (set() if synthetic_only or _cleared(case) else content_labels)
    base = policy.decide(top_level(labels), dest_class)
    decision = policy.escalate(base, case["user_risk"])
    reason = _reason(labels, decision, base, dest_name, case)
    return {
        "decision": decision,
        "enforced": _enforced(decision, mode),
        "labels": sorted(labels),
        "trail": trail,
        "reason": reason,
        "products": _products(case, labels, dest_class, decision, base),
        "destination": {"name": dest_name, "class": dest_class},
    }


def _synthetic(case: dict) -> bool:
    return case["source"] is not None and SOURCES[case["source"]]["synthetic"]


def _cleared(case: dict) -> bool:
    return any(h["kind"] in _CLEARS_ALL and h.get("approved") for h in case["hops"])


def _enforced(decision: str, mode: str) -> str:
    if mode == "monitor" and decision != "allow":
        return f"would {decision} (monitor mode: logged, not enforced)"
    return {"allow": "allowed and logged", "warn": "user coached, action allowed after confirm",
            "block": "blocked at the endpoint"}[decision]


def _reason(labels, decision, base, dest_name, case) -> str:
    if not labels:
        why = "no sensitive lineage found"
        if case["source"] is None:
            return ("Allow: no lineage was observed and the content shows no sensitive pattern. "
                    "This is a known gap, not a clean bill of health.")
        if _synthetic(case):
            why = "the source is a registered synthetic fixture, so card-like content is not real data"
        elif _cleared(case):
            why = "an approved publish step cleared the labels before this action"
        return f"Allow: {why}."
    text = f"{decision.capitalize()}: data labelled {', '.join(sorted(labels))} is going to {dest_name}."
    if decision != base:
        text += " Policy raised this from warn to block because the insider-risk signal is elevated."
    return text


def _products(case, labels, dest_class, decision, base) -> list[dict]:
    src = SOURCES.get(case["source"])
    out = [
        {"product": "Data security posture", "says": f"{src['name']} in {src['system']} is tagged "
         f"{', '.join(sorted(source_labels(case['source']))) or 'no sensitive label'}"
         if src else "no known source was recorded for this content"},
        {"product": "Endpoint lineage", "says": f"{case['os']} agent saw {len(case['hops'])} "
         f"step(s) from the source to the action" if case["hops"] else
         f"{case['os']} agent saw no trail from any known source"},
        {"product": "AI security", "says": f"destination class: {policy.DEST_CLASSES[dest_class]}"
         + (" (agent tool call)" if case["agent"] else "")},
    ]
    if case["user_risk"] == "elevated":
        out.append({"product": "Insider risk", "says": "user is flagged elevated: "
                    + "warnings are treated as blocks"})
    return out
