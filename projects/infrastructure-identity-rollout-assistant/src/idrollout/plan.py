"""Inventory parsing, risk derivation and the generated access configuration.

Everything here is deterministic. The language model never produces the configuration.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

import yaml

KINDS = {"ssh", "kubernetes", "database"}
LEVELS = ("read", "write", "admin")
PRINCIPALS = {
    "ssh": {"read": "ops-ro", "write": "deploy", "admin": "ops"},
    "kubernetes": {"read": "view", "write": "edit", "admin": "cluster-admin"},
    "database": {"read": "readonly", "write": "app_rw", "admin": "dba"},
}
JOIN = {"aws": "iam", "gcp": "gcp", "azure": "azure"}
STATIC_AUTH = {"static-keys", "shared-kubeconfig", "shared-password", "long-lived-token"}
DEFAULT_TTL = 8
MACHINE_TTL = 1
MAX_BYTES = 200_000


class InventoryError(ValueError):
    pass


def level_rank(level: str) -> int:
    return LEVELS.index(level)


def hours(ttl: str) -> int:
    m = re.fullmatch(r"(\d+)h", str(ttl))
    if not m:
        raise InventoryError(f"bad duration {ttl!r}, expected a number of hours such as 8h")
    return int(m.group(1))


@dataclass
class Inventory:
    raw: dict
    name: str
    cloud: str
    notes: str
    idp: dict
    policy: dict
    resources: dict[str, dict]
    teams: list[dict]
    machines: list[dict]
    samples: list[dict]
    deployed: dict | None


def _need(cond: bool, msg: str):
    if not cond:
        raise InventoryError(msg)


def parse_inventory(text: str) -> Inventory:
    _need(len(text) <= MAX_BYTES, "inventory too large")
    try:
        raw = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        raise InventoryError(f"not valid YAML: {str(exc).splitlines()[0]}") from exc
    _need(isinstance(raw, dict), "inventory must be a mapping")
    for key in ("customer", "idp", "resources", "teams"):
        _need(key in raw, f"missing section: {key}")
    idp = raw["idp"]
    _need(isinstance(idp, dict) and idp.get("type") in ("oidc", "saml") and idp.get("emits_claim"),
          "idp needs type (oidc or saml) and emits_claim")
    _need(isinstance(raw["resources"], list) and raw["resources"], "resources must be a non-empty list")
    resources: dict[str, dict] = {}
    for r in raw["resources"]:
        _need(isinstance(r, dict) and r.get("id") and r.get("kind") in KINDS,
              f"each resource needs an id and kind in {sorted(KINDS)}")
        _need(r["id"] not in resources, f"duplicate resource {r['id']}")
        _need(r.get("env", "prod") in ("prod", "staging", "dev"), f"{r['id']}: env must be prod, staging or dev")
        resources[r["id"]] = {"env": "prod", "auth": "static-keys", "owner": "platform", "network": "direct", **r}

    def check_needs(owner: str, needs):
        for n in needs or []:
            _need(n.get("resource") in resources, f"{owner}: unknown resource {n.get('resource')!r}")
            _need(n.get("level") in LEVELS, f"{owner}: level must be one of {LEVELS}")

    teams = raw["teams"] or []
    for t in teams:
        _need(t.get("group"), "each team needs a group")
        check_needs(t["group"], t.get("needs"))
    machines = raw.get("machines") or []
    for m in machines:
        _need(m.get("id"), "each machine needs an id")
        check_needs(m["id"], m.get("needs"))
    for s in raw.get("samples") or []:
        _need(isinstance(s, dict) and s.get("id") and s.get("resource") in resources
              and s.get("expect") in ("allow", "deny", "online", "offline"),
              "each sample needs an id, a known resource and expect: allow, deny, online or offline")
        _need(s.get("level", "read") in LEVELS, f"sample {s['id']}: bad level")
    policy = {"max_ttl_hours": 12, "prod_admin": "request", **(raw.get("policy") or {})}
    _need(policy["prod_admin"] in ("request", "standing"), "policy.prod_admin must be request or standing")
    return Inventory(raw, str(raw["customer"]), str(raw.get("cloud", "")), str(raw.get("notes", "")), idp, policy,
                     resources, teams, machines, raw.get("samples") or [], raw.get("deployed"))


def _entry(res: dict, level: str, via: str | None = None) -> dict:
    e = {"resource": res["id"], "level": level, "principal": PRINCIPALS[res["kind"]][level]}
    if via:
        e["via"] = via
    return e


def generate(inv: Inventory) -> dict:
    """The access configuration the plan calls for, as a plain mapping (dumped to YAML for display)."""
    roles = []
    mappings: dict[str, list[str]] = {}
    for team in inv.teams:
        access, prod = [], False
        for need in team.get("needs") or []:
            res = inv.resources[need["resource"]]
            prod |= res["env"] == "prod"
            request = res["env"] == "prod" and need["level"] == "admin" and inv.policy["prod_admin"] == "request"
            access.append(_entry(res, need["level"], "request" if request else None))
        ttl = min(DEFAULT_TTL, inv.policy["max_ttl_hours"])
        roles.append({"name": team["group"], "max_ttl": f"{ttl}h", "require_mfa": prod, "access": access})
        mappings[team["group"]] = [team["group"]]
    machines = []
    for m in inv.machines:
        machines.append({"name": m["id"], "ttl": f"{MACHINE_TTL}h", "credential": "short-lived-cert",
                         "access": [_entry(inv.resources[n["resource"]], n["level"]) for n in m.get("needs") or []]})
    agents = []
    for res in inv.resources.values():
        agents.append({"resource": res["id"], "join": JOIN.get(inv.cloud, "token"),
                       "mode": "relay" if res["network"] == "private-no-egress" else "direct"})
    return {"version": 1,
            "sso": {"connector": f"{inv.idp.get('name', 'idp')}-{inv.idp['type']}", "type": inv.idp["type"],
                    "claim": inv.idp["emits_claim"], "mappings": mappings},
            "roles": roles, "machines": machines, "agents": agents}


def dump(config: dict) -> str:
    return yaml.safe_dump(config, sort_keys=False, default_flow_style=False, width=120)


NOTE_RULES = [
    (re.compile(r"\bpci\b|\bsox\b|\bhipaa\b|audit", re.I), "high",
     "A compliance audit is named: turn on session recording and audit export in phase 1, not at the end."),
    (re.compile(r"freeze|change window|holiday", re.I), "medium",
     "A change freeze is named: schedule the production cutover outside it and say so in the plan."),
    (re.compile(r"air-?gapped|no internet|offline", re.I), "high",
     "Part of the estate has no internet path: agents there need a relay or a local proxy."),
    (re.compile(r"contractor|vendor", re.I), "medium",
     "External people need access: scope them to named non-production resources with short certificates."),
    (re.compile(r"break-?glass|emergency", re.I), "medium",
     "An emergency path is expected: define a break-glass role with approval and alerting before cutover."),
]


def derive_risks(inv: Inventory) -> list[dict]:
    risks: list[dict] = []

    def add(severity: str, text: str, kind: str, ref: str, quote: str):
        risks.append({"id": f"R{len(risks) + 1}", "severity": severity, "text": text,
                      "source": {"kind": kind, "ref": ref, "quote": quote}})

    for r in inv.resources.values():
        if r["auth"] in STATIC_AUTH:
            sev = "high" if r["env"] == "prod" else "medium"
            add(sev, f"{r['id']} is reached with {r['auth']}: the credential must be retired after certificates work.",
                "inventory", r["id"], f"auth: {r['auth']}")
        if r["network"] == "private-no-egress":
            add("high", f"{r['id']} cannot dial out, so an agent there needs a relay.", "inventory", r["id"],
                "network: private-no-egress")
    for m in inv.machines:
        if m.get("auth") in STATIC_AUTH:
            add("high", f"Machine identity {m['id']} holds {m['auth']} today.", "inventory", m["id"], f"auth: {m['auth']}")
        if m.get("kind") == "ai-agent":
            add("medium", f"AI agent {m['id']} gets read-only, one-hour certificates and every action is audited.",
                "inventory", m["id"], f"kind: {m['kind']}")
    if not inv.idp.get("mfa", True):
        add("high", "The identity provider does not enforce a second factor; production roles require it at the access layer.",
            "inventory", "idp", "mfa: false")
    mapped = {t["group"] for t in inv.teams}
    for g in inv.idp.get("groups") or []:
        if g not in mapped:
            add("low", f"IdP group {g} has no declared needs and gets no role.", "inventory", "idp", f"group: {g}")
    sentences = [x.strip() for x in re.split(r"(?<=[.!?])\s+|\n+", inv.notes) if x.strip()]
    for pat, sev, text in NOTE_RULES:
        hit = next((x for x in sentences if pat.search(x)), None)
        if hit:
            add(sev, text, "notes", "notes", hit)
    return risks


def build_plan(inv: Inventory) -> dict:
    res = list(inv.resources.values())
    envs = {e: [r for r in res if r["env"] == e] for e in ("dev", "staging", "prod")}
    nodes = sum(int(r.get("count", 1)) for r in res if r["kind"] == "ssh")
    static = [r["id"] for r in res if r["auth"] in STATIC_AUTH] + [m["id"] for m in inv.machines if m.get("auth") in STATIC_AUTH]
    owners = sorted({r["owner"] for r in res})
    pre = envs["dev"] + envs["staging"]
    phases = [
        {"n": 1, "title": "Foundation", "owner": "field engineer + customer IAM",
         "work": f"Stand up the proxy and auth service, connect the {inv.idp['type'].upper()} provider, "
                 f"map {len(inv.teams)} group(s) to roles."},
        {"n": 2, "title": "Non-production agents", "owner": ", ".join(owners),
         "work": f"Install agents on {len(pre)} non-production resource(s); people log in with certificates beside the old path."},
        {"n": 3, "title": "Production agents", "owner": ", ".join(owners),
         "work": f"Install agents on {len(envs['prod'])} production resource(s) covering {nodes} SSH node(s) in total."},
        {"n": 4, "title": "Machine identities", "owner": "platform",
         "work": f"Replace {len(inv.machines)} machine credential(s) with {MACHINE_TTL}-hour certificates."},
        {"n": 5, "title": "Cutover", "owner": "platform + security",
         "work": f"Retire {len(static)} static credential(s) after a week of certificate-only logins."},
        {"n": 6, "title": "Training and first review", "owner": "field engineer",
         "work": f"Train {len(inv.teams)} team(s); the first business review reports the share of resources on certificates."},
    ]
    return {"customer": inv.name, "cloud": inv.cloud, "idp": f"{inv.idp['type'].upper()} ({inv.idp.get('name', 'idp')})",
            "phases": phases,
            "counts": {"resources": len(res), "ssh_nodes": nodes, "roles": len(inv.teams), "machines": len(inv.machines),
                       "static_credentials": len(static)},
            "risks": derive_risks(inv)}
