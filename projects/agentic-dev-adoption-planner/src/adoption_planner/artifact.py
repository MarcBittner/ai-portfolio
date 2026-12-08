"""Terraform for the reference architecture, and the validator that gates 'ready'.

The validator reads the rendered text, not the dict it was built from, so a hand edit is caught too."""
from __future__ import annotations

import json
import re
from typing import Any

from .arch import plan
from .extract import first, tags_of

CLOUD = {
    "aws": {"cluster": "eks", "secrets": "secrets-manager", "audit": "s3-object-lock", "identity": "irsa"},
    "azure": {"cluster": "aks", "secrets": "key-vault", "audit": "log-analytics-immutable",
              "identity": "workload-identity"},
}
SAFE_CRED = {"vault", "irsa", "workload-identity"}
OPEN_DEST = re.compile(r"0\.0\.0\.0/0|\*")


def build_spec(c: dict[str, Any]) -> dict[str, Any]:
    p = plan(c)
    tags = tags_of(p["facts"])
    cloud = p["architecture"]["cloud"]
    cl = CLOUD[cloud]
    spec: dict[str, Any] = {
        "cloud": cloud,
        "cluster_name": f"{c['id']}-agents",
        "workspace_namespace": "workspaces",
        "regions": ["primary", "secondary"] if "dr" in tags else ["primary"],
        "egress_mode": "gateway-only",
        "egress_allow": [f"{c['gateway']}:443", f"{c['registry']}:443"],
        "credential_source": cl["secrets"],
        "workload_identity": cl["identity"],
        "audit_sink": cl["audit"],
        "human_approval": ["merge", "deploy"] if "human_gate" in tags else ["merge"],
    }
    if "idp" in tags:
        spec["idp_group_sync"] = "scim"
    if "tls_inspect" in tags:
        spec["extra_ca_bundle"] = "corp-inspection-ca.pem"
    if "split_dns" in tags:
        spec["private_dns_zone"] = c["domain"]
    if "overlay_net" in tags:
        spec["ingress"] = "overlay"
    return spec


def render(spec: dict[str, Any]) -> str:
    lines = ['module "agent_platform" {', '  source = "./modules/agent-platform"']
    lines += [f"  {k} = {json.dumps(v)}" for k, v in spec.items()]
    lines.append("}")
    return "\n".join(lines) + "\n"


def parse(text: str) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for line in text.splitlines():
        m = re.match(r"^\s*(\w+)\s*=\s*(.+?)\s*$", line)
        if m:
            try:
                out[m.group(1)] = json.loads(m.group(2))
            except ValueError:
                out[m.group(1)] = m.group(2)
    return out


def _check(cid: str, ok: bool, detail: str, source: str = "-") -> dict[str, Any]:
    return {"check": cid, "ok": ok, "detail": detail, "source": source}


def validate(c: dict[str, Any], text: str) -> dict[str, Any]:
    p = plan(c)
    facts = p["facts"]
    tags = tags_of(facts)
    s = parse(text)
    src = lambda t: (first(facts, t) or {}).get("note", "-")  # noqa: E731
    allow = s.get("egress_allow") or []
    checks = [
        _check("egress is gateway-only", s.get("egress_mode") == "gateway-only", f"egress_mode={s.get('egress_mode')}",
               src("airgap")),
        _check("no open destination in the allowlist", bool(allow) and not any(OPEN_DEST.search(a) for a in allow),
               f"{len(allow)} entries"),
        _check("credentials come from the secret manager", s.get("credential_source") in {
            "secrets-manager", "key-vault"}, f"credential_source={s.get('credential_source')}", src("env_keys")),
        _check("audit sink configured", bool(s.get("audit_sink")), f"audit_sink={s.get('audit_sink')}",
               src("no_audit")),
        _check("merge needs a human", "merge" in (s.get("human_approval") or []),
               f"human_approval={s.get('human_approval')}", src("human_gate")),
    ]
    if "tls_inspect" in tags:
        checks.append(_check("inspection CA is trusted in workspaces", bool(s.get("extra_ca_bundle")),
                             f"extra_ca_bundle={s.get('extra_ca_bundle')}", src("tls_inspect")))
    if "idp" in tags:
        checks.append(_check("identity groups synced", bool(s.get("idp_group_sync")),
                             f"idp_group_sync={s.get('idp_group_sync')}", src("idp")))
    if "split_dns" in tags:
        checks.append(_check("gateway name resolves in the private zone", bool(s.get("private_dns_zone")),
                             f"private_dns_zone={s.get('private_dns_zone')}", src("split_dns")))
    if "dr" in tags:
        checks.append(_check("second region deployed", len(s.get("regions") or []) > 1,
                             f"regions={s.get('regions')}", src("dr")))
    checks.append(_replay(c, allow))
    failing = [k for k in checks if not k["ok"]]
    return {"ready": not failing, "checks": checks, "failing": [k["check"] for k in failing]}


def _replay(c: dict[str, Any], allow: list[str]) -> dict[str, Any]:
    hosts = {a.rsplit(":", 1)[0] for a in allow}
    bad = []
    for e in c["events"]:
        why = ("destination not allowed" if e["dest"] not in hosts else
               "credential taken from environment" if e["cred_src"] not in SAFE_CRED else
               "TLS verification failed" if not e["tls_ok"] else
               "no audit record" if not e["audited"] else "")
        if why:
            bad.append({"id": e["id"], "why": why})
    n = len(c["events"])
    detail = f"{n - len(bad)} of {n} recorded agent sessions would run under this policy"
    if bad:
        reasons = sorted({b["why"] for b in bad})
        detail += "; blocked for: " + ", ".join(reasons)
    r = _check("recorded sessions replay cleanly", not bad, detail, "events")
    r["blocked"] = bad
    return r


def build(c: dict[str, Any]) -> dict[str, Any]:
    text = render(build_spec(c))
    res = validate(c, text)
    return {"terraform": text, "validation": res, "status": "ready" if res["ready"] else "blocked"}
