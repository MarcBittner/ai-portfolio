"""Rules decide the cause; the model proposes one with cited evidence and code checks it."""

from __future__ import annotations

import json
import re

from . import llm, slo
from .sim import NOW, Scenario

CAUSES = {"matcher_stalled": "restart_matcher", "bad_release": "rollback", "processor_degraded": "failover", "capacity": "scale_out",
          "transient": "none", "unknown": "escalate"}


def rules(sc: Scenario) -> tuple[str, list[str]]:
    ev = sc.evidence
    if slo.evaluate(sc.series[sc.service], slo.SLOS[sc.service], NOW)["decision"] != "page":
        return "transient", [e.id for e in ev if e.kind == "log"]
    proc = [e for e in ev if e.facts.get("processor_a_error_pct", 0) >= 3 or e.facts.get("dependency") == "processor-a"]
    if len(proc) >= 2:
        return "processor_degraded", [e.id for e in proc]
    full = [e for e in ev if e.facts.get("pool_pct", 0) >= 95 or e.facts.get("pool")]
    if len(full) >= 2:
        return "capacity", [e.id for e in full]
    stalled = [e for e in ev if e.facts.get("oldest_unacked_s", 0) >= 600 or e.facts.get("stalled")]
    if len(stalled) >= 2:
        return "matcher_stalled", [e.id for e in stalled]
    deploys = [e for e in ev if e.facts.get("service") == sc.service and 0 <= sc.onset - e.minute <= 15]
    from_release = [e for e in ev if e.facts.get("from_release")]
    if deploys and from_release:
        return "bad_release", [e.id for e in deploys + from_release]
    return "unknown", [e.id for e in ev if e.kind == "log"]


SYSTEM = ('You are the on-call investigator for a expense card and payments platform on Google Cloud. Reply with JSON only: '
          '{"cause": one of matcher_stalled|bad_release|processor_degraded|capacity|transient|unknown, '
          '"evidence": [ids you relied on], "why": "one short sentence"}. '
          'A deploy near the start is not proof by itself. Use unknown when nothing explains the errors.')


def parse(text: str, known: set[str]) -> dict:
    match = re.search(r"\{.*\}", text, re.S)
    if not match:
        raise ValueError("model reply had no JSON")
    data = json.loads(match.group(0))
    cause, cited = data.get("cause"), data.get("evidence")
    if cause not in CAUSES:
        raise ValueError(f"model named an unlisted cause: {cause!r}")
    if not isinstance(cited, list) or not cited or not all(isinstance(c, str) for c in cited):
        raise ValueError("model cited no evidence")
    # Small models often cite the whole line ("E2 14:00 ...") where the id was asked for.
    cited = list(dict.fromkeys(re.sub(r"^\[?(E\d+)\b.*", r"\1", c, flags=re.S) for c in cited))
    invented = [c for c in cited if c not in known]
    if invented:
        raise ValueError(f"model cited evidence that does not exist: {', '.join(invented)}")
    return {"cause": cause, "evidence": cited, "why": str(data.get("why", ""))[:240]}


def prompt(sc: Scenario) -> str:
    state = slo.evaluate(sc.series[sc.service], slo.SLOS[sc.service], NOW)
    lines = [f"Service {sc.service}. Alert state: {state['decision']}. Burn rate 1h {state['burn_1h']}x, 5m {state['burn_5m']}x. "
             f"Errors began {NOW - sc.onset} minutes ago."]
    return "\n".join(lines + [f"{e.id} {e.text}" for e in sc.evidence])


def commands(sc: Scenario, cause: str) -> list[str]:
    """What the on-call engineer would run next. Shown on the page, never executed."""
    workload = "reconciliation-matcher" if sc.service == "reconciliation" else sc.service
    logs = ("gcloud logging read 'resource.type=\"k8s_container\" resource.labels.container_name=\""
            f"{workload}\" severity>=ERROR' --freshness=1h --limit=20")
    extra = {"matcher_stalled": ["gcloud pubsub subscriptions describe card-transactions-matcher",
                                 f"kubectl -n payments rollout restart deployment/{workload}"],
             "bad_release": [f"helm history {workload} -n payments", f"helm rollback {workload} -n payments --wait"],
             "capacity": ["gcloud sql instances describe payments-db", "kubectl -n payments top pods"],
             "processor_degraded": [f"kubectl -n payments logs deployment/{workload} --since=15m | grep processor-a"]}
    return [logs, *extra.get(cause, [])]


def investigate(sc: Scenario, visitor: str = "", use_model: bool = True) -> dict:
    cause, cited = rules(sc)
    model: dict = {"used": False, "note": "model not asked"}
    if use_model:
        try:
            answer = llm.chat(SYSTEM, prompt(sc), visitor, max_tokens=90, timeout=45)
            model = {"used": True, "tier": answer.tier, "label": answer.label, "raw": answer.text[:400]}
            try:
                model.update(parse(answer.text, {e.id for e in sc.evidence}))
                model["agrees"] = model["cause"] == cause
            except (ValueError, AttributeError) as exc:
                model["rejected"] = str(exc)
        except llm.LLMUnavailable as exc:
            model = {"used": False, "note": f"no model answered ({exc}); rules only"}
    return {"cause": cause, "evidence": cited, "action": CAUSES[cause], "commands": commands(sc, cause), "model": model}
