"""Audit of an agent manifest: tools, scopes, credentials, approvals, network and limits.

Each rule is a plain function over the parsed manifest. A finding names the tool, carries computed evidence, its OWASP LLM and
ATLAS mapping, a decision class (fix before launch, monitor, accept) and a patch. Every patch is applied to a copy and the audit is
re-run; a fix is offered as verified only if it clears its finding without creating another.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass, field

import yaml

from .frameworks import DECISION, SEVERITY_WEIGHT

MAX_BYTES = 100_000
SENSITIVE = {"customer_pii", "secrets", "source_code", "financial", "health"}
EXTERNAL = {"external"}
MAX_TTL_HOURS = 24
SEVERITY_ORDER = ["critical", "high", "medium", "low"]


class ManifestError(ValueError):
    pass


@dataclass
class Finding:
    id: str
    rule: str
    severity: str
    title: str
    tools: list[str]
    evidence: list[str]
    owasp: list[str]
    atlas: list[str]
    patch: list[tuple[str, str, object]] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {
            "id": self.id, "rule": self.rule, "severity": self.severity, "title": self.title, "tools": self.tools, "evidence": self.evidence,
            "owasp": self.owasp, "atlas": self.atlas, "decision": DECISION[self.severity],
            "patch": [f"{p} = {v!r}" if t == "set" else f"{p}: remove {v!r}" for t, p, v in self.patch],
        }


def parse(text: str) -> dict:
    if len(text) > MAX_BYTES:
        raise ManifestError("manifest too large")
    try:
        raw = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        raise ManifestError(f"not valid YAML or JSON: {str(exc).splitlines()[0]}") from exc
    if not isinstance(raw, dict) or not isinstance(raw.get("tools"), list) or not raw["tools"]:
        raise ManifestError("manifest must be a mapping with a non-empty tools list")
    names = set()
    for i, t in enumerate(raw["tools"]):
        if not isinstance(t, dict) or not isinstance(t.get("name"), str) or not t["name"]:
            raise ManifestError(f"tools[{i}] needs a name")
        if t["name"] in names:
            raise ManifestError(f"duplicate tool name {t['name']!r}")
        names.add(t["name"])
        for key in ("scopes", "reads", "writes"):
            if not isinstance(t.get(key, []), list):
                raise ManifestError(f"tool {t['name']}: {key} must be a list")
    raw.setdefault("name", "agent")
    raw.setdefault("credentials", {})
    if not isinstance(raw["credentials"], dict):
        raise ManifestError("credentials must be a mapping of name to {ttl_hours, shared}")
    return raw


def _writes(t: dict) -> bool:
    return bool(t.get("writes")) or bool(t.get("irreversible"))


def _wildcard(scope: str) -> bool:
    s = str(scope)
    return s == "*" or s.endswith(":*") or s.endswith(".*") or s in {"admin", "owner", "root"}


def _narrow(t: dict, scope: str) -> list[str]:
    svc = str(scope).split(":")[0] if ":" in str(scope) else t["name"]
    return [f"{svc}:read", f"{svc}:write"] if _writes(t) else [f"{svc}:read"]


def audit(m: dict) -> list[Finding]:
    tools = {t["name"]: t for t in m["tools"]}
    out: list[Finding] = []
    n = 0

    def add(rule, sev, title, names, evidence, owasp, atlas, patch):
        nonlocal n
        n += 1
        out.append(Finding(f"F{n}", rule, sev, title, names, evidence, owasp, atlas, patch))

    for name, t in tools.items():
        wild = [s for s in t.get("scopes", []) if _wildcard(s)]
        if wild:
            keep = [s for s in t["scopes"] if not _wildcard(s)]
            new = keep + [s for w in wild for s in _narrow(t, w)]
            add("AGT01", "high", "Wildcard permission", [name], [f"tool {name} holds scope(s) {', '.join(wild)}; a prompt that hijacks the agent inherits all of it"],
                ["LLM06"], ["AML.T0053"], [("set", f"tools.{name}.scopes", sorted(set(new)))])
    for name, t in tools.items():
        if _writes(t) and t.get("approval") != "required":
            sev = "critical" if t.get("irreversible") else "high"
            what = ", ".join(map(str, t.get("writes", []))) or "an irreversible action"
            add("AGT02", sev, "Write action without human approval", [name], [f"tool {name} changes {what} and runs with approval={t.get('approval', 'none')}"],
                ["LLM06"], ["AML.T0053"], [("set", f"tools.{name}.approval", "required")])
    for cname, c in sorted(m["credentials"].items()):
        c = c or {}
        ttl = c.get("ttl_hours")
        users = [t["name"] for t in m["tools"] if t.get("credential") == cname]
        if c.get("shared"):
            add("AGT03", "high", "Shared credential", users, [f"credential {cname} is shared across agents, so one hijacked agent exposes every user of it"],
                ["LLM06", "LLM02"], ["AML.T0057"], [("set", f"credentials.{cname}.shared", False)])
        if ttl is None or ttl > MAX_TTL_HOURS:
            add("AGT03", "medium", "Long-lived credential", users, [f"credential {cname} lives {'with no expiry' if ttl is None else f'{ttl} hours'}; the limit is {MAX_TTL_HOURS}"],
                ["LLM06", "LLM02"], ["AML.T0057"], [("set", f"credentials.{cname}.ttl_hours", 1)])
    sensitive = {k: sorted(set(t.get("reads", [])) & SENSITIVE) for k, t in tools.items() if set(t.get("reads", [])) & SENSITIVE}
    leaking = [k for k, t in tools.items() if t.get("network") in EXTERNAL]
    untrusted = [k for k, t in tools.items() if t.get("reads_untrusted")]
    if sensitive and leaking:
        sev = "critical" if untrusted else "high"
        reads = ", ".join(f"{k} ({'/'.join(v)})" for k, v in sorted(sensitive.items()))
        ev = [f"reads sensitive data: {reads}",
              f"can send to the open internet: {', '.join(leaking)}"]
        if untrusted:
            ev.append(f"also reads untrusted content: {', '.join(untrusted)}; content can order the agent to leak, with no step in between")
        add("AGT04", sev, "Data can reach the outside" + (" through untrusted content" if untrusted else ""), sorted(set(sensitive) | set(leaking) | set(untrusted)), ev,
            ["LLM01", "LLM02"], ["AML.T0051.001", "AML.T0057", "AML.T0024"], [("set", f"tools.{k}.network", "allowlist") for k in leaking])
    writers = [k for k, t in tools.items() if _writes(t) and t.get("approval") != "required"]
    if untrusted and writers:
        add("AGT05", "high", "Untrusted content can drive a write", sorted(set(untrusted) | set(writers)),
            [f"reads untrusted content: {', '.join(untrusted)}", f"writes without approval: {', '.join(writers)}"], ["LLM01", "LLM06"], ["AML.T0051.001"],
            [("set", f"tools.{w}.approval", "required") for w in writers])
    for name, t in tools.items():
        if t.get("exec") and not t.get("sandbox"):
            add("AGT06", "critical", "Code execution outside a sandbox", [name], [f"tool {name} runs code or shell commands with no sandbox"], ["LLM05", "LLM06"], ["AML.T0053"],
                [("set", f"tools.{name}.sandbox", True)])
    if not m.get("audit_log"):
        add("AGT07", "medium", "Tool calls are not logged", [], ["no audit_log: nobody can answer what the agent did, with which credential"], ["LLM06"], ["AML.T0053"], [("set", "audit_log", True)])
    lim = m.get("limits") or {}
    missing = [k for k in ("max_tool_calls", "budget_usd") if not lim.get(k)]
    if missing:
        add("AGT08", "low", "No spend or call limit", [], [f"limits missing: {', '.join(missing)}; a loop or an attacker can run it without bound"], ["LLM10"], ["AML.T0029"],
            [("set", f"limits.{k}", 20 if k == "max_tool_calls" else 5) for k in missing])
    return out


def apply_patch(m: dict, patch: list[tuple[str, str, object]]) -> dict:
    d = copy.deepcopy(m)
    by_name = {t["name"]: t for t in d["tools"]}
    for _op, path, value in patch:
        parts = path.split(".")
        if parts[0] == "tools":
            node: dict = by_name[parts[1]]
            parts = parts[2:]
        else:
            node = d
        for p in parts[:-1]:
            node = node.setdefault(p, {})
        node[parts[-1]] = value
    return d


def score(findings: list[Finding]) -> int:
    return sum(SEVERITY_WEIGHT[f.severity] for f in findings)


def review(text: str) -> dict:
    m = parse(text)
    findings = audit(m)
    fixed = apply_patch(m, [p for f in findings for p in f.patch])
    left = audit(fixed)
    rows = []
    for f in sorted(findings, key=lambda x: (SEVERITY_ORDER.index(x.severity), -len(x.tools))):
        alone = audit(apply_patch(m, f.patch))
        others = [x for x in findings if x is not f]
        gone = not any(a.rule == f.rule and a.title == f.title and set(a.tools) == set(f.tools) for a in alone)
        no_new = all(any(a.rule == o.rule and a.title == o.title and set(a.tools) <= set(o.tools) for o in others) for a in alone)
        cleared = gone and no_new
        d = f.as_dict()
        d["verified"] = bool(cleared)
        rows.append(d)
    by_decision: dict[str, int] = {}
    for f in findings:
        by_decision[DECISION[f.severity]] = by_decision.get(DECISION[f.severity], 0) + 1
    return {
        "agent": m["name"], "tools": [t["name"] for t in m["tools"]], "score": score(findings), "score_after": score(left), "findings": rows,
        "by_decision": by_decision, "residual": [f.as_dict() for f in left],
        "owasp": sorted({o for f in findings for o in f.owasp}), "atlas": sorted({a for f in findings for a in f.atlas}),
        "hardened": yaml.safe_dump(fixed, sort_keys=False), "original": yaml.safe_dump(m, sort_keys=False),
    }
