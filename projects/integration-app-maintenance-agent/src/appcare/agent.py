"""The repair loop: run the visible checks, make one fix for what failed, run again.

The offline planner is deterministic and stands in for a coding model. It sees the partner's sample payloads and the
visible contract tests, never the hidden eval cases.
"""
from __future__ import annotations

import copy
import difflib
import json
import re
from typing import Any

from . import gate, llm, runtime
from .catalog import APPS, Ticket

MAX_STEPS = 5


def _norm(v: Any) -> str:
    return str(v).strip().lower()


def _find(value: Any, payload: dict[str, Any], like: str) -> str | None:
    hits = [p for p, v in runtime.leaves(payload).items() if _norm(v) == _norm(value)]
    tail = like.split(".")[-1]
    return max(hits, key=lambda p: difflib.SequenceMatcher(None, tail, p).ratio()) if hits else None


def _next_fix(t: Ticket, m: dict[str, Any], result: dict[str, Any]) -> str | None:
    failed = {c["name"] for c in result["checks"] if not c["ok"]}
    if "contract tests" in failed:
        moved = []
        for target, path in m["map"].items():
            if runtime.lookup(t.new_sample, path) is None:
                new = _find(runtime.lookup(t.old_sample, path), t.new_sample, path)
                if new:
                    m["map"][target] = new
                    moved.append(f"{path} -> {new}")
        when = m.get("when")
        if when and runtime.lookup(t.new_sample, when["path"]) is None:
            new = _find(when["equals"], t.new_sample, when["path"])
            if new:
                moved.append(f"filter {when['path']} == {when['equals']} -> {new} == {runtime.lookup(t.new_sample, new)}")
                m["when"] = {"path": new, "equals": runtime.lookup(t.new_sample, new)}
        if moved:
            m["api_version"] = "2026-01"
            return "Matched sample values between the old and new payload: " + "; ".join(moved)
    if "permissions are declared" in failed:
        add = sorted(gate.needed_scopes(m) - set(m["scopes"]))
        m["scopes"] += add
        return f"The new fields need a permission the app does not have; declared {', '.join(add)}"
    if "real webhooks are accepted" in failed and "previous" not in m["secrets"]:
        m["secrets"] += ["previous"]
        return "Accept both the old and new signing secret during the rotation window; verification stays on"
    if "a retried webhook writes once" in failed and t.retry_pair:
        a, b = (runtime.leaves(e) for e in t.retry_pair)
        stable = [k for k in a if a[k] == b.get(k) and k.endswith("_id")]
        if stable:
            m["dedupe_key"] = stable[0]
            return f"Compared two deliveries of one event: dedupe on {stable[0]}, which does not change on retry"
    if "load test at peak" in failed:
        if not m["cache_lookups"]:
            m["cache_lookups"] = True
            return "Load test is over the limit: cache the account lookup instead of calling it per event"
        if not m["batch_writes"]:
            m["batch_writes"] = True
            return "Still over the limit: write all subscriber fields in one call"
    return None


def repair(t: Ticket) -> dict[str, Any]:
    m = copy.deepcopy(t.manifest)
    steps = []
    result = gate.run(t, m, include_hidden=False)
    for _ in range(MAX_STEPS):
        failed = [c for c in result["checks"] if not c["ok"]]
        if not failed:
            break
        action = _next_fix(t, m, result)
        if not action:
            steps.append({"saw": [c["name"] for c in failed], "did": "No safe fix found; handing to a person"})
            break
        steps.append({"saw": [f"{c['name']}: {c['detail']}" for c in failed], "did": action})
        result = gate.run(t, m, include_hidden=False)
    final = gate.run(t, m)
    return {"steps": steps, "manifest": m, "result": final, "pr": pull_request(t, m, final, steps)}


def diff(a: dict[str, Any], b: dict[str, Any]) -> str:
    x, y = (json.dumps(v, indent=2).splitlines() for v in (a, b))
    return "\n".join(difflib.unified_diff(x, y, "manifest.json (live)", "manifest.json (proposed)", lineterm="", n=2))


def pull_request(t: Ticket, m: dict[str, Any], result: dict[str, Any], steps: list[dict[str, Any]]) -> dict[str, Any]:
    passed = sum(c["ok"] for c in result["checks"])
    body = [f"Why: {t.notice}", "What changed:"] + [f"- {s['did']}" for s in steps]
    body += [f"Checked: {passed}/{len(result['checks'])} gates pass, including a {gate.LOAD_MINUTES}-minute load test at "
             f"{t.peak_per_min} events/min.",
             f"Needs from a human: {result['why']}.",
             "Rollback: redeploy the previous manifest; no data migration."]
    return {"title": f"{t.id} {APPS[t.app].name}: {t.title.lower()}", "body": "\n".join(body), "diff": diff(t.manifest, m)}


PROMPT = ("You repair an integration. Reply with JSON only, no prose: "
          '{"map":{"email":"dot.path","first_name":"dot.path","product":"dot.path"},"when":{"path":"dot.path","equals":"value"} or null}. '
          "Paths must exist in the NEW payload.")


def model_proposal(t: Ticket, visitor: str = "") -> dict[str, Any]:
    ask = (f"Notice: {t.notice}\nCurrent: {json.dumps({'map': t.manifest['map'], 'when': t.manifest['when']})}\n"
           f"OLD payload: {json.dumps(t.old_sample)}\nNEW payload: {json.dumps(t.new_sample)}")
    try:
        reply = llm.chat(PROMPT, ask, visitor, max_tokens=160)
    except llm.LimitReached:
        return {"ok": False, "source": "model is busy, try again in a few seconds"}
    if reply is None:
        return {"ok": False, "source": "no model answered"}
    source = llm.source_label(reply)
    parsed = parse_proposal(reply.text)
    if parsed is None:
        return {"ok": False, "source": source, "rejected": "reply was not the requested JSON", "raw": reply.text[:600]}
    m = {**copy.deepcopy(t.manifest), **parsed}
    m["scopes"] = sorted(set(m["scopes"]) | gate.needed_scopes(m))
    return {"ok": True, "source": source, "manifest": m, "result": gate.run(t, m), "diff": diff(t.manifest, m)}


def parse_proposal(text: str) -> dict[str, Any] | None:
    found = re.search(r"\{.*\}", text, re.S)
    if not found:
        return None
    try:
        d = json.loads(found.group(0))
        mapping, when = d["map"], d.get("when")
        if not mapping or not all(isinstance(k, str) and isinstance(v, str) for k, v in mapping.items()):
            return None
        if when is not None:
            when = {"path": str(when["path"]), "equals": str(when["equals"])}
        return {"map": mapping, "when": when}
    except (ValueError, KeyError, TypeError, AttributeError):
        return None
