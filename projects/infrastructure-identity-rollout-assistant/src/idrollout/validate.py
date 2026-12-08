"""Deterministic validation of an access configuration: static checks plus replay of recorded access samples."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field

from .plan import Inventory, InventoryError, hours, level_rank

CAUSES = {
    "SSO_CLAIM_MISMATCH": ("The login connector reads a different claim than the identity provider sends",
                           "Every person is denied at login because no groups are found in the token."),
    "GROUP_UNMAPPED": ("An identity-provider group has no role mapping",
                       "Members of that group sign in and get no role."),
    "K8S_PRINCIPAL_MISSING": ("A Kubernetes access entry names no Kubernetes group",
                              "The login works but kubectl is forbidden."),
    "TTL_OVER_POLICY": ("A certificate lifetime exceeds the policy maximum",
                        "A person removed from the identity provider keeps access until the certificate expires."),
    "STANDING_PROD_ADMIN": ("Production admin access is standing, policy says request-based",
                            "Admin on production is available without an approval."),
    "MFA_OFF_PROD": ("A role that reaches production does not require a second factor",
                     "Production is reachable with a single factor."),
    "WILDCARD_SCOPE": ("A role is scoped to every resource",
                       "The role reaches production although the team only needs named resources."),
    "AGENT_MISSING": ("A resource has no agent in the configuration", "The resource cannot be reached with certificates."),
    "AGENT_UNREACHABLE": ("An agent on a network without outbound access is configured to dial out directly",
                          "The agent never connects to the proxy."),
    "MACHINE_STATIC_CRED": ("A machine identity still uses a static credential",
                            "A leaked token works until someone rotates it."),
}
FEEDBACK = {
    "SSO_CLAIM_MISMATCH": "Login failure for a missing claim should say which claim name was expected and which names the token carried.",
    "GROUP_UNMAPPED": "Show unmapped identity-provider groups in the connector status so a missing mapping is visible before users hit it.",
    "K8S_PRINCIPAL_MISSING": "Warn at role creation when a Kubernetes resource is granted with no group or user to impersonate.",
    "TTL_OVER_POLICY": "Let an admin set an organisation-wide maximum certificate lifetime that role definitions cannot exceed.",
    "STANDING_PROD_ADMIN": "A role template for 'admin through approval' would avoid hand-written request rules.",
    "MFA_OFF_PROD": "Offer a lint that flags roles touching production without a second-factor requirement.",
    "WILDCARD_SCOPE": "Warn when a role selector matches every resource.",
    "AGENT_MISSING": "A coverage view of inventory versus enrolled agents would show gaps during rollout.",
    "AGENT_UNREACHABLE": "Agent install output should test the outbound path and name the relay option when it fails.",
    "MACHINE_STATIC_CRED": "A migration report listing machine identities still on static credentials would drive the cutover.",
}


@dataclass
class Report:
    issues: list[dict] = field(default_factory=list)
    replay: list[dict] = field(default_factory=list)
    audit: list[dict] = field(default_factory=list)

    @property
    def failed_samples(self) -> list[dict]:
        return [r for r in self.replay if not r["pass"]]

    @property
    def passed(self) -> bool:
        return not self.issues and not self.failed_samples

    def codes(self) -> set[str]:
        return {i["code"] for i in self.issues}

    def as_dict(self) -> dict:
        return {"passed": self.passed, "issues": self.issues, "replay": self.replay, "audit": self.audit,
                "samples_passed": sum(r["pass"] for r in self.replay), "samples_total": len(self.replay)}


def check_shape(cfg) -> None:
    if not isinstance(cfg, dict):
        raise InventoryError("configuration must be a mapping")
    if not isinstance(cfg.get("sso"), dict):
        raise InventoryError("configuration needs an sso section")
    for key in ("roles", "machines", "agents"):
        items = cfg.get(key) or []
        if not isinstance(items, list) or not all(isinstance(i, dict) for i in items):
            raise InventoryError(f"{key} must be a list of mappings")
    for coll in ("roles", "machines"):
        for item in cfg.get(coll) or []:
            acc = item.get("access") or []
            if not isinstance(acc, list) or not all(isinstance(a, dict) for a in acc):
                raise InventoryError(f"{coll}: access must be a list of mappings")
            if coll == "roles":
                hours(item.get("max_ttl", "0h"))
            else:
                hours(item.get("ttl", "0h"))


def _issue(code: str, ref: str, text: str, detail: str = "") -> dict:
    return {"code": code, "title": CAUSES[code][0], "impact": CAUSES[code][1], "detail": detail,
            "evidence": [{"kind": "config", "ref": ref, "text": text}]}


def static_checks(cfg: dict, inv: Inventory) -> list[dict]:
    out: list[dict] = []
    sso = cfg["sso"]
    if sso.get("claim") != inv.idp["emits_claim"]:
        out.append(_issue("SSO_CLAIM_MISMATCH", "sso.claim",
                          f"connector claim: {sso.get('claim')}; identity provider sends: {inv.idp['emits_claim']}"))
    mappings = sso.get("mappings") or {}
    roles = {r.get("name"): r for r in cfg.get("roles") or []}
    for team in inv.teams:
        mapped = [r for r in mappings.get(team["group"], []) if r in roles]
        if not mapped:
            out.append(_issue("GROUP_UNMAPPED", f"sso.mappings.{team['group']}", f"no role mapped for group {team['group']}"))
    limit = inv.policy["max_ttl_hours"]
    for role in cfg.get("roles") or []:
        name = role.get("name")
        if hours(role.get("max_ttl", "0h")) > limit:
            out.append(_issue("TTL_OVER_POLICY", f"roles.{name}.max_ttl",
                              f"max_ttl: {role.get('max_ttl')}; policy maximum: {limit}h"))
        reaches_prod = False
        for e in role.get("access") or []:
            res = inv.resources.get(e.get("resource"))
            if e.get("resource") == "*":
                out.append(_issue("WILDCARD_SCOPE", f"roles.{name}.access", f"resource: '*' ({e.get('level')})"))
                continue
            if res is None:
                continue
            reaches_prod |= res["env"] == "prod"
            if res["kind"] == "kubernetes" and not e.get("principal"):
                out.append(_issue("K8S_PRINCIPAL_MISSING", f"roles.{name}.access.{res['id']}",
                                  f"resource: {res['id']}; principal: (none)"))
            if (res["env"] == "prod" and e.get("level") == "admin" and inv.policy["prod_admin"] == "request"
                    and e.get("via") != "request"):
                out.append(_issue("STANDING_PROD_ADMIN", f"roles.{name}.access.{res['id']}",
                                  f"resource: {res['id']}; level: admin; via: {e.get('via', 'standing')}"))
        if reaches_prod and not role.get("require_mfa"):
            out.append(_issue("MFA_OFF_PROD", f"roles.{name}.require_mfa", f"require_mfa: {role.get('require_mfa', False)}"))
    for m in cfg.get("machines") or []:
        if m.get("credential") != "short-lived-cert":
            out.append(_issue("MACHINE_STATIC_CRED", f"machines.{m.get('name')}.credential",
                              f"credential: {m.get('credential')}"))
        if hours(m.get("ttl", "0h")) > 1:
            out.append(_issue("TTL_OVER_POLICY", f"machines.{m.get('name')}.ttl", f"ttl: {m.get('ttl')}; machine maximum: 1h"))
    agents = {a.get("resource"): a for a in cfg.get("agents") or []}
    for res in inv.resources.values():
        a = agents.get(res["id"])
        if a is None:
            out.append(_issue("AGENT_MISSING", f"agents.{res['id']}", f"no agent entry for {res['id']}"))
        elif res["network"] == "private-no-egress" and a.get("mode") != "relay":
            out.append(_issue("AGENT_UNREACHABLE", f"agents.{res['id']}",
                              f"mode: {a.get('mode')}; network: {res['network']}"))
    return out


def decide(cfg: dict, inv: Inventory, s: dict) -> tuple[str, str]:
    """Returns (outcome, reason) for one recorded sample; outcome is allow, deny, online or offline."""
    kind = s.get("kind", "access")
    if kind == "agent":
        a = {x.get("resource"): x for x in cfg.get("agents") or []}.get(s["resource"])
        if a is None:
            return "offline", "no_agent"
        res = inv.resources[s["resource"]]
        if res["network"] == "private-no-egress" and a.get("mode") != "relay":
            return "offline", "unreachable"
        return "online", "connected"
    res = inv.resources[s["resource"]]
    need = level_rank(s.get("level", "read"))
    if kind == "machine":
        m = {x.get("name"): x for x in cfg.get("machines") or []}.get(s["who"])
        if m is None:
            return "deny", "no_machine"
        if s.get("replay_static"):
            return ("deny", "static_replay_rejected") if m.get("credential") == "short-lived-cert" \
                else ("allow", "static_credential_accepted")
        entries = m.get("access") or []
    else:
        sso = cfg["sso"]
        values = {inv.idp["emits_claim"]: s.get("groups", [])}.get(sso.get("claim"))
        if values is None:
            return "deny", "no_claim"
        names = [r for v in values for r in (sso.get("mappings") or {}).get(v, [])]
        roles = [r for r in cfg.get("roles") or [] if r.get("name") in names]
        if not roles:
            return "deny", "no_mapping"
        if kind == "offboarded":
            for role in roles:
                covers = any(e.get("resource") in (res["id"], "*") for e in role.get("access") or [])
                if covers and hours(role.get("max_ttl", "0h")) > s["hours_after_removal"]:
                    return "allow", "certificate_still_valid"
            return "deny", "certificate_expired"
        entries = [e for r in roles for e in r.get("access") or []]
    pending = "no_access"
    for e in entries:
        if e.get("resource") not in (res["id"], "*") or level_rank(e.get("level", "read")) < need:
            continue
        if res["kind"] == "kubernetes" and not e.get("principal"):
            pending = "k8s_forbidden"
            continue
        if e.get("via") == "request" and not s.get("request"):
            pending = "needs_request"
            continue
        return "allow", "granted"
    return "deny", pending


def replay(cfg: dict, inv: Inventory) -> tuple[list[dict], list[dict]]:
    rows, audit = [], []
    for s in inv.samples:
        outcome, reason = decide(cfg, inv, s)
        who = s.get("who") or s["resource"]
        row = {"id": s["id"], "kind": s.get("kind", "access"), "who": who, "resource": s["resource"],
               "level": s.get("level", ""), "expect": s["expect"], "outcome": outcome, "reason": reason,
               "pass": outcome == s["expect"], "note": s.get("note", "")}
        rows.append(row)
        prev = audit[-1]["hash"] if audit else "0" * 64
        entry = {"seq": len(audit) + 1, "actor": who, "action": row["kind"], "target": s["resource"],
                 "outcome": outcome, "reason": reason, "prev": prev}
        entry["hash"] = hashlib.sha256(json.dumps(entry, sort_keys=True).encode()).hexdigest()
        audit.append(entry)
    return rows, audit


def validate(cfg: dict, inv: Inventory) -> Report:
    check_shape(cfg)
    rep = Report(issues=static_checks(cfg, inv))
    rep.replay, rep.audit = replay(cfg, inv)
    return rep
