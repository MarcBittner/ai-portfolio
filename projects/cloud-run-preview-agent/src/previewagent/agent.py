"""The delivery agent: plan the environment, pass the gate, check the running code, then stop for a person."""
import json
from importlib.resources import files

from . import catalog, changes, gate


def load_plan(number: int, settings: dict) -> dict:
    name = catalog.plan_key(number, settings) + ".json"
    return json.loads(files("previewagent").joinpath("plans", name).read_text())


def run(number: int, settings: dict, fixed: bool = False) -> dict:
    pr = catalog.PULL_REQUESTS[number]
    services = catalog.services_for(number)
    steps = [{"title": "Read the pull request", "state": "ok",
              "detail": f"Changed {', '.join(pr['files'])}. Preview needs {', '.join(services)} and nothing else."}]
    current = dict(settings)
    attempts = []
    while True:
        plan = load_plan(number, current)
        found = gate.findings(plan)
        attempts.append({"settings": dict(current), "findings": found,
                         "resources": [{"action": "+".join(c["change"]["actions"]), "address": c["address"]}
                                       for c in plan["resource_changes"]]})
        count = len(attempts)
        steps.append({"title": f"terraform plan, attempt {count}", "state": "ok",
                      "detail": f"{len(plan['resource_changes'])} resources in environment pr-{number}."})
        if not found:
            steps.append({"title": "Policy gate", "state": "ok", "detail": "No findings."})
            break
        rules = sorted({f["rule"] for f in found})
        steps.append({"title": "Policy gate", "state": "blocked", "detail": "Blocked: " + ", ".join(rules) + "."})
        if not all(f["agent_can_fix"] for f in found):
            steps.append({"title": "Waiting for a person", "state": "waiting",
                          "detail": "The agent may not decide who sees patient data. Nothing was deployed."})
            return _result(number, "needs_person", current, steps, attempts, [], "")
        patch = {key: value for rule in rules for key, value in gate.FIXES[rule].items()}
        current.update(patch)
        steps.append({"title": "Agent changes the request", "state": "fixed",
                      "detail": ", ".join(f"{k} = {json.dumps(v)}" for k, v in patch.items()) + ", then plans again."})
    steps.append({"title": "Speculative deploy (simulated)", "state": "ok",
                  "detail": f"New revision of {', '.join(services)} with 0% of traffic, before any human review."})
    rows, source = changes.smoke(pr["check"], fixed)
    passed = all(r["passed"] for r in rows)
    steps.append({"title": "Smoke checks on the pull request's code", "state": "ok" if passed else "blocked",
                  "detail": f"{sum(r['passed'] for r in rows)} of {len(rows)} passed."})
    steps.append({"title": "Waiting for a person", "state": "waiting",
                  "detail": "Ready for review. Promotion needs your approval." if passed else
                  "A check failed, so this revision cannot be promoted."})
    return _result(number, "ready" if passed else "checks_failed", current, steps, attempts, rows, source)


def _result(number, verdict, settings, steps, attempts, rows, source):
    return {"number": number, "verdict": verdict, "settings": settings, "steps": steps, "attempts": attempts,
            "checks": rows, "source": source}


def rollout(result: dict) -> list[dict]:
    if result["verdict"] != "ready":
        raise ValueError("Only a preview that passed the gate and its checks can be promoted")
    return [{"revision_traffic": share, "detail": f"{share}% of production traffic on the new revision (simulated)"}
            for share in (10, 50, 100)]
