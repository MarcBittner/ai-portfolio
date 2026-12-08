"""Incident analysis: every number comes from code. The model, when used, only writes one summary sentence that is checked before it is shown."""

import re
import statistics
from collections import Counter

from sre_pairing import model, scenarios

BURN_PAGE = 14.4
FREEZE_BELOW = 0.25
CATEGORY = {
    "change": ("a release or config change shortly before the first errors",
               ["Roll back or disable the change first, then investigate.", "Add a canary stage with automatic rollback on the 5xx burn alert.", "Add a tenant-config schema check to the pipeline."]),
    "capacity-hot-tenant": ("one tenant using most of a shared capacity limit",
                            ["Add a per-tenant rate limit in front of the table.", "Alarm on throttled requests per tenant, not only per table.", "Review autoscaling lag for write bursts."]),
    "backpressure": ("an event consumer running at its concurrency limit while producers keep sending",
                     ["Raise reserved concurrency or add a queue between the rule and the function.", "Alarm on dead-letter queue depth and failed invocations.",
                      "Write a redrive runbook for the dead-letter queue."]),
    "expiry": ("a certificate that expired before renewal took effect",
               ["Attach the renewed certificate and verify with a handshake test.", "Alarm on days-to-expiry for every certificate.",
                "Make renewal part of infrastructure as code with a failing check."]),
}
SUMMARY_SYSTEM = ("You help an SRE write a blameless postmortem. Write exactly one plain sentence, under 35 words, that says what kind of failure happened and which "
                  "service it hit. Do not write any digits, ids or names of people.")


def _rate(rows: list[dict]) -> float:
    req = sum(r["req"] for r in rows)
    return sum(r["err"] for r in rows) / req if req else 0.0


def _onset(rows: list[dict]) -> int | None:
    base = statistics.median(r["err"] / r["req"] for r in rows[:20])
    limit = max(5 * base, 0.01)
    for i in range(len(rows) - 2):
        if all(r["err"] / r["req"] > limit for r in rows[i:i + 3]):
            return rows[i]["m"]
    return None


def _recovery(rows: list[dict], onset: int) -> int | None:
    base = statistics.median(r["err"] / r["req"] for r in rows[:20])
    for r in rows[onset:]:
        if r["m"] > onset + 2 and r["err"] / r["req"] < 3 * base + 0.002:
            return r["m"]
    return None


def burn(rows: list[dict], at: int, window: int, slo: float) -> float:
    return _rate(rows[max(0, at - window + 1): at + 1]) / (1 - slo)


def _classify(code: str, top_share: float, change: dict | None) -> str:
    if change:
        return "change"
    if code == "ProvisionedThroughputExceededException":
        return "capacity-hot-tenant" if top_share > 0.6 else "capacity"
    if code == "TooManyRequestsException":
        return "backpressure"
    if code == "CertificateExpired":
        return "expiry"
    return "unknown"


def analyse(sid: str) -> dict:
    d = scenarios.build(sid)
    onsets = {}
    for name, rows in d["metrics"].items():
        o = _onset(rows)
        if o is not None:
            onsets[name] = o
    if not onsets:
        sample = [r for r in d["logs"] if r["level"] == "WARN"]
        return {"id": sid, "incident": False, "category": "none", "first_service": "", "facts": [
            {"id": "F1", "text": "no service crossed its error threshold for three minutes in a row"},
            {"id": "F2", "text": f"{len(sample)} warning lines ({Counter(r['code'] for r in sample).most_common(1)[0][0]}) come from clients; they do not count against the SLO"}],
            "timeline": [{"t": scenarios.clock(e["m"]), "kind": e["kind"], "text": e["text"]} for e in d["events"]], "budget": None, "postmortem": None,
            "verdict": "No customer-impacting incident. The 4xx alarm is a scanner; tune it instead of paging."}
    first = min(onsets, key=lambda s: (onsets[s], s))
    rows = d["metrics"][first]
    on = onsets[first]
    rec = _recovery(rows, on)
    end = rec if rec is not None else scenarios.MINUTES - 1
    errs = [r for r in d["logs"] if r["service"] == first and on <= r["m"] <= end and r["level"] == "ERROR"]
    code, code_n = Counter(r["code"] for r in errs).most_common(1)[0]
    tenants = Counter(r["tenant"] for r in errs)
    top_t, top_n = tenants.most_common(1)[0]
    share = top_n / len(errs)
    change = next((e for e in d["events"] if e["kind"] in ("deploy", "config") and e["service"] == first and 0 <= on - e["m"] <= 15), None)
    cat = _classify(code, share, change)
    peak = max(range(on, end + 1), key=lambda m: rows[m]["err"] / rows[m]["req"])
    slo = scenarios.SERVICES[first]["slo"]
    b5, b60 = burn(rows, peak, 5, slo), burn(rows, peak, 60, slo)
    allowed = scenarios.SERVICES[first]["rpm"] * 43200 * (1 - slo)
    lost = sum(r["err"] for r in rows[on:end + 1])
    spent = d["prior_spent"] + lost / allowed
    left = max(0.0, 1 - spent)
    ripple = sorted((s, scenarios.clock(o)) for s, o in onsets.items() if s != first)
    facts = [
        {"id": "F1", "text": f"first service over threshold: {first}, at {scenarios.clock(on)}"},
        {"id": "F2", "text": f"dominant error: {code}, {code_n} of {len(errs)} sampled error lines"},
        {"id": "F3", "text": f"{len(tenants)} distinct tenants in the sampled error lines of {scenarios.TENANTS_TOTAL:,}; the busiest ({top_t}) has {share:.0%} of the lines"},
        {"id": "F4", "text": f"burn rate at peak {scenarios.clock(peak)}: {b5:.1f}x over 5 minutes and {b60:.1f}x over 60 minutes (page at {BURN_PAGE}x on both)"},
        {"id": "F5", "text": f"{lost:,} failed requests; assumed {d['prior_spent']:.0%} of the 30-day budget was already spent, now {spent:.0%}"},
    ]
    if change:
        facts.append({"id": "F6", "text": f"{change['text']} at {scenarios.clock(change['m'])}, {on - change['m']} min before the first errors"})
    if ripple:
        facts.append({"id": "F7", "text": "later effects: " + ", ".join(f"{s} from {t}" for s, t in ripple)})
    timeline = [{"t": scenarios.clock(e["m"]), "kind": e["kind"], "text": e["text"]} for e in d["events"]]
    timeline.append({"t": scenarios.clock(on), "kind": "onset", "text": f"{first} error rate crosses threshold"})
    timeline += [{"t": scenarios.clock(o), "kind": "ripple", "text": f"{s} error rate crosses threshold"} for s, o in sorted(onsets.items(), key=lambda x: x[1]) if s != first]
    timeline.append({"t": scenarios.clock(peak), "kind": "peak", "text": f"worst minute, {rows[peak]['err'] / rows[peak]['req']:.1%} errors on {first}"})
    if rec is not None:
        timeline.append({"t": scenarios.clock(rec), "kind": "recovered", "text": f"{first} back under threshold"})
    timeline.sort(key=lambda r: r["t"])
    freeze = left < FREEZE_BELOW
    budget = {"slo": slo, "prior_spent": d["prior_spent"], "spent": round(spent, 3), "left": round(left, 3), "burn_5m": round(b5, 1), "burn_60m": round(b60, 1),
              "would_page": b5 >= BURN_PAGE and b60 >= BURN_PAGE, "freeze": freeze,
              "decision": ("Freeze non-critical releases on " + first + ": under " + f"{FREEZE_BELOW:.0%}" + " of the error budget is left.") if freeze
              else f"Releases may continue: {left:.0%} of the error budget is left."}
    why, actions = CATEGORY.get(cat, ("a cause the rules do not recognise", ["Escalate to a human; no automatic classification."]))
    post = {"title": f"Postmortem draft: {first} {code}", "impact": f"{len(tenants)}+ tenants saw errors for about {(rec or end) - on} minutes; {lost:,} requests failed.",
            "root_cause": f"Hypothesis from log evidence: {why}.", "actions": actions,
            "timeline": timeline, "blameless": "Written about the system and its checks, not about people."}
    return {"id": sid, "incident": True, "category": cat, "first_service": first, "facts": facts, "timeline": timeline, "budget": budget, "postmortem": post,
            "verdict": f"Incident on {first}: {why}."}


def _summary_ok(text: str, first: str) -> str | None:
    if re.search(r"\d", text):
        return "contains digits"
    if not (20 <= len(text) <= 260):
        return "wrong length"
    if first.split("-")[0] not in text.lower():
        return "does not name the service"
    return None


def with_summary(sid: str, use_model: bool, visitor: str = "") -> dict:
    res = analyse(sid)
    if not res["postmortem"]:
        res["summary"] = {"source": "code", "text": res["verdict"]}
        return res
    template = f"{res['verdict'].rstrip('.')}, seen first as {res['facts'][1]['text'].split(',')[0].replace('dominant error: ', '')}."
    res["summary"] = {"source": "template", "text": template}
    if use_model:
        cause = CATEGORY[res["category"]][0] if res["category"] in CATEGORY else "an unrecognised cause"
        out = model.chat(SUMMARY_SYSTEM, f"Service: {res['first_service']}. Cause: {cause}. Write the sentence.", 60, visitor)
        if out is None:
            res["summary"]["note"] = "no gateway configured, template used"
        elif "error" in out:
            res["summary"]["note"] = f"model call failed ({out['error']}), template used"
        else:
            bad = _summary_ok(out["text"].strip().splitlines()[0] if out["text"].strip() else "", res["first_service"])
            res["model"] = {"tier": out["tier"], "label": out.get("label", ""), "model": out.get("model", ""), "raw": out["text"][:300], "rejected": bad}
            if bad is None:
                res["summary"] = {"source": "model, checked", "text": out["text"].strip().splitlines()[0]}
            else:
                res["summary"]["note"] = f"model sentence rejected ({bad}); template shown instead"
    return res


