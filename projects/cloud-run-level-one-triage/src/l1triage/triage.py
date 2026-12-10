"""Percentiles, burn-rate paging, cause scoring and routing. All decisions are made here, not by the model."""

from __future__ import annotations

import math

from .sim import MINUTES, SCENARIOS, Scenario, requests_for

BUDGET = 0.01
RULES = (
    {"name": "fast burn", "long": 60, "short": 5, "limit": 14.4, "action": "page"},
    {"name": "medium burn", "long": 360, "short": 30, "limit": 6.0, "action": "page"},
    {"name": "slow burn", "long": 360, "short": 30, "limit": 1.0, "action": "ticket"},
)
PROVEN, MARGIN = 0.6, 0.25

CAUSES = {
    "cold_start": ("Cloud Run cold starts", "Keep warm instances so a burst does not wait for containers to boot.",
                   'resource "google_cloud_run_v2_service" "svc" {\n  template {\n    scaling {\n'
                   "-     min_instance_count = 0\n+     min_instance_count = 3\n    }\n  }\n}"),
    "bad_revision": ("Bad new revision", "Send traffic back to the previous revision, then debug.",
                     "gcloud run services update-traffic {service} --to-revisions={service}-previous=100"),
    "firestore_contention": ("Firestore write contention", "Spread writes off the hot document and retry with backoff.",
                             "gcloud logging read 'resource.labels.service_name=\"{service}\" AND textPayload:\"contention\"' --freshness=2h"),
    "secret_access": ("Service account lost access to a secret", "Grant the service account access to the secret, through Terraform.",
                      'resource "google_secret_manager_secret_iam_member" "svc" {\n+  secret_id = "pharmacy-api-key"\n'
                      '+  role      = "roles/secretmanager.secretAccessor"\n+  member    = "serviceAccount:{service}@PROJECT.iam.gserviceaccount.com"\n}'),
}


def percentile(values: list[float], q: float) -> float:
    ordered = sorted(values)
    return ordered[max(0, math.ceil(q * len(ordered)) - 1)]


def is_bad(r, sc: Scenario) -> bool:
    return r.status >= 500 or r.ms > sc.slo_ms


def burn(reqs, sc, window: int) -> float:
    recent = [r for r in reqs if r.minute >= MINUTES - window]
    return sum(is_bad(r, sc) for r in recent) / len(recent) / BUDGET


def _share(items, test) -> float:
    return sum(map(test, items)) / len(items) if items else 0.0


def _strength(share: float) -> float:
    return 1.0 if share >= 0.7 else 0.5 if share >= 0.35 else 0.0


def score_causes(reqs, sc: Scenario) -> tuple[list[dict], list[dict]]:
    window = [r for r in reqs if sc.onset <= r.minute < sc.onset + sc.length]
    before = [r for r in reqs if r.minute < sc.onset]
    bad = [r for r in window if is_bad(r, sc)]
    deploy = next((e for e in sc.events if e[1] == "deploy" and 0 <= sc.onset - e[0] <= 15), None)
    secret = next((e for e in sc.events if e[1] == "secret" and 0 <= sc.onset - e[0] <= 15), None)

    cold = _share(bad, lambda r: r.cold)
    errors = _share(bad, lambda r: r.status >= 500 and r.revision == "new" and not r.denied)
    fs = _share(bad, lambda r: r.firestore_ms > sc.slo_ms)
    denied = _share(bad, lambda r: r.denied)
    starts_now, starts_before = _share(window, lambda r: r.cold), _share(before, lambda r: r.cold)

    evidence: list[dict] = []

    def ev(text: str) -> str:
        eid = f"E{len(evidence) + 1}"
        evidence.append({"id": eid, "text": text})
        return eid

    e_cold = ev(f"{cold:.0%} of bad requests waited on a cold instance")
    e_starts = ev(f"cold-start share went from {starts_before:.1%} to {starts_now:.1%}")
    e_deploy = ev(f"deploy before onset: {deploy[2]}" if deploy else "no deploy in the 15 minutes before onset")
    e_errors = ev(f"{errors:.0%} of bad requests are errors on the new revision")
    e_fs = ev(f"{fs:.0%} of bad requests spent longer than the latency target inside Firestore")
    contention = next((line for line in sc.logs if "contention" in line), None)
    e_cont = ev(f"log: {contention}" if contention else "no contention errors in the logs")
    e_denied = ev(f"{denied:.0%} of bad requests are permission denied")
    e_secret = ev(f"change before onset: {secret[2]}" if secret else "no secret or IAM change before onset")

    table = {
        "cold_start": [(0.6 * _strength(cold), e_cold), (0.25 if starts_now > max(0.02, 3 * starts_before) else 0, e_starts),
                       (0 if deploy else 0.15, e_deploy)],
        "bad_revision": [(0.35 if deploy else 0, e_deploy), (0.65 * _strength(errors), e_errors)],
        "firestore_contention": [(0.7 * _strength(fs), e_fs), (0.3 if contention else 0, e_cont)],
        "secret_access": [(0.7 * _strength(denied), e_denied), (0.3 if secret else 0, e_secret)],
    }
    causes = [{"key": key, "name": CAUSES[key][0], "score": round(sum(w for w, _ in checks), 2),
               "evidence": [e for w, e in checks if w]} for key, checks in table.items()]
    causes.sort(key=lambda c: -c["score"])
    return causes, evidence


def triage(key: str, seed: int = 0) -> dict:
    sc = SCENARIOS[key]
    reqs = requests_for(key, seed)
    rules = []
    for rule in RULES:
        long_, short = burn(reqs, sc, rule["long"]), burn(reqs, sc, rule["short"])
        rules.append({**rule, "long_burn": round(long_, 1), "short_burn": round(short, 1),
                      "fires": long_ > rule["limit"] and short > rule["limit"]})
    firing = next((r for r in rules if r["fires"]), None)
    action = firing["action"] if firing else "none"

    window = [r for r in reqs if sc.onset <= r.minute < sc.onset + sc.length]
    ms = [r.ms for r in window]
    latency = {"mean": round(sum(ms) / len(ms)), "p50": round(percentile(ms, 0.5)),
               "p95": round(percentile(ms, 0.95)), "p99": round(percentile(ms, 0.99))}
    error_rate = _share(window, lambda r: r.status >= 500)

    causes, evidence = score_causes(reqs, sc)
    top, second = causes[0], causes[1]
    proven = top["score"] >= PROVEN and top["score"] - second["score"] >= MARGIN
    if action == "none":
        severity, verdict = "not an incident", "no_page"
        route = "Nobody is paged. The spike is logged for the weekly review."
        causes, evidence = [], []
    else:
        verdict = top["key"] if proven else "unsure"
        if action == "ticket":
            severity, route = "SEV3", "Ticket for the owning team, next business day."
        elif sc.patient_facing and error_rate >= 0.05:
            severity, route = "SEV1", "Page on-call now. Escalate to the incident commander after 5 minutes unacknowledged."
        else:
            severity, route = "SEV2", "Page on-call. Escalate to the secondary after 15 minutes unacknowledged."
        if verdict == "unsure":
            route += " Cause not proven: also page the incident commander with both candidates."

    fix = None
    if verdict in CAUSES:
        _, why, change = CAUSES[verdict]
        fix = {"why": why, "change": change.replace("{service}", sc.service)}
    page = None
    if action == "page":
        page = {"routing_key": "<from Secret Manager>", "event_action": "trigger", "dedup_key": f"{sc.service}:slo",
                "payload": {"summary": f"{severity} {sc.service}: {firing['name']} {firing['long_burn']}x error budget",
                            "severity": "critical" if severity == "SEV1" else "error", "source": f"cloud-run/{sc.service}",
                            "custom_details": {"probable_cause": CAUSES[verdict][0] if verdict in CAUSES else "not proven"}}}
    return {"key": key, "title": sc.title, "alert": sc.alert, "service": sc.service, "slo_ms": sc.slo_ms,
            "latency": latency, "error_rate": round(error_rate, 3), "rules": rules, "action": action, "severity": severity,
            "verdict": verdict, "causes": causes, "evidence": evidence, "events": [e[2] for e in sc.events],
            "logs": list(sc.logs), "route": route, "fix": fix, "pagerduty": page, "series": series(reqs)}


def series(reqs, step: int = 5) -> list[dict]:
    out = []
    for start in range(0, MINUTES, step):
        ms = [r.ms for r in reqs if start <= r.minute < start + step]
        out.append({"minute": start, "mean": round(sum(ms) / len(ms)), "p99": round(percentile(ms, 0.99))})
    return out
