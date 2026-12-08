"""Integration design (connectors, least-privilege permissions, enabled checks) and the validator that gates 'ready'."""

from __future__ import annotations

import re
from typing import Any

from . import llm
from .catalog import CONNECTORS, TESTS, read_only
from .checks import evaluate_test
from .coverage import connected, coverage

ALL_SCOPES = {s for t in TESTS.values() for s in t["scopes"]}


def build_artifact(c: dict[str, Any], use_llm: bool = False, visitor: str = "") -> dict[str, Any]:
    conns = []
    for name in sorted(connected(c)):
        tests = [t for t, d in TESTS.items() if d["connector"] == name]
        scopes = sorted({s for t in tests for s in TESTS[t]["scopes"]})
        conns.append({"connector": name, "auth": CONNECTORS[name]["auth"], "permissions": scopes, "tests": tests})
    art = {"customer": c["id"], "connectors": conns}
    art["access_request"] = access_request(c, art, use_llm, visitor)
    return art


def _template(c: dict[str, Any], art: dict[str, Any]) -> str:
    lines = [f"Hello, here is the access we need to run the {c['name']} evaluation. Everything is read-only:"]
    for k in art["connectors"]:
        lines.append(f"- {k['connector']} ({k['auth']}): " + ", ".join(k["permissions"]))
    lines.append("Nothing is written or changed in your environment. Revoke any time.")
    return "\n".join(lines)


def access_request(c: dict[str, Any], art: dict[str, Any], use_llm: bool, visitor: str) -> dict[str, str]:
    base = _template(c, art)
    if not use_llm or not llm.enabled():
        return {"text": base, "source": llm.source_label(None)}
    asked = {s for k in art["connectors"] for s in k["permissions"]}
    try:
        reply = _ask(art, visitor)
    except llm.LimitReached as e:
        return {"text": base, "source": e.label}
    if reply and accepts_request(reply.text, asked):
        return {"text": reply.text, "source": llm.source_label(reply)}
    return {"text": base, "source": llm.source_label(reply, used_fallback=reply is not None)}


def _ask(art: dict[str, Any], visitor: str) -> llm.Reply | None:
    return llm.chat(
        "You write a short, friendly access-request email from a solutions engineer to a customer's IT admin. "
        "Mention every permission exactly as written and no other permission. Say it is read-only.",
        "Permissions to request:\n" + "\n".join(f"- {k['connector']}: " + ", ".join(k["permissions"]) for k in art["connectors"]),
        visitor,
        260,
    )


def accepts_request(text: str, asked: set[str]) -> bool:
    """Every requested permission named verbatim, no catalog permission that was not requested, says read-only."""
    others = ALL_SCOPES - asked
    return all(s in text for s in asked) and not any(s in text for s in others) and bool(re.search(r"read[- ]only", text, re.I))


def validate(c: dict[str, Any], art: dict[str, Any]) -> dict[str, Any]:
    systems = connected(c)
    out, failing, findings, usable = [], [], [], set()
    for k in art["connectors"]:
        name, checks = k["connector"], []

        def add(check: str, ok: bool, detail: str, test: str = "", _n=name, _checks=checks) -> None:
            _checks.append({"check": check, "test": test, "ok": ok, "detail": detail})
            if not ok:
                failing.append({"connector": _n, "check": check, "test": test, "detail": detail})

        if name not in systems or name not in CONNECTORS:
            add("connector_in_stack", False, f"{name} is not part of this customer's stack")
            out.append({"connector": name, "checks": checks})
            continue
        writes = [s for s in k["permissions"] if not read_only(s)]
        add("read_only", not writes, "all permissions are read-only" if not writes else "write-capable: " + ", ".join(writes))
        granted = set(c["granted"].get(name, []))
        missing = sorted(set(k["permissions"]) - granted)
        add("granted_by_customer", not missing, "customer approved every requested permission" if not missing else "not approved: " + ", ".join(missing))
        for t in k["tests"]:
            spec = TESTS.get(t)
            if spec is None or spec["connector"] != name:
                add("known_test", False, f"{t} is not a {name} check", t)
                continue
            lacking = sorted(set(spec["scopes"]) - set(k["permissions"]))
            add("permissions_cover_test", not lacking, "requested permissions cover this check" if not lacking else "missing: " + ", ".join(lacking), t)
            res = evaluate_test(t, c["samples"].get(spec["sample"]))
            ran = res["outcome"] != "error"
            add("runs_on_recorded_sample", ran, res["detail"] if not ran else f"ran on the recorded {spec['sample']}: {res['outcome']}", t)
            if ran and not lacking and not missing and not writes:
                usable.add(t)
                for f in res["findings"]:
                    findings.append({"test": t, "title": spec["title"], "finding": f})
        out.append({"connector": name, "checks": checks})
    ready = not failing
    return {
        "ready": ready,
        "connectors": out,
        "failing": failing,
        "findings": findings,
        "coverage": [coverage(c, fw, usable) for fw in c["frameworks"]],
    }
