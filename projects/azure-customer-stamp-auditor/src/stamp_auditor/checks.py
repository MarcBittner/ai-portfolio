"""Isolation, identity, pipeline, resilience and observability rules over a fleet of stamps."""

from __future__ import annotations

import ipaddress
from collections import defaultdict
from typing import Any

from .fleet import PAIRS, Fleet, Stamp

SEV = {"high": 3, "medium": 2, "low": 1}
PRIVILEGED = {"Owner", "User Access Administrator", "Contributor"}
MAX_SECRET_AGE = 90
MAX_DR_TEST_AGE = 180


def _f(rule: str, sev: str, s: Stamp, title: str, why: str, fix: str, control: str, evidence: dict[str, Any]) -> dict[str, Any]:
    return {"id": f"{rule}:{s.customer}", "rule": rule, "severity": sev, "customer": s.customer, "title": title,
            "why": why, "fix": fix, "control": control, "evidence": evidence}


def total_minutes(s: Stamp) -> int:
    return sum(x.minutes for x in s.dr_steps)


def check_stamp(s: Stamp) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    if s.pipeline_auth != "oidc":
        out.append(_f("P1", "high", s, "Pipeline authenticates with a client secret",
                      f"A long-lived secret ({s.pipeline_secret_age_days} days old) can be copied out of the repository settings "
                      "and used from anywhere. A federated workload identity issues a token per run.",
                      "azuread_application_federated_identity_credential on the deploy identity; delete the client secret",
                      "SOC 2 CC6.1 logical access", {"auth": s.pipeline_auth, "age_days": s.pipeline_secret_age_days}))
        if s.pipeline_secret_age_days > MAX_SECRET_AGE:
            out.append(_f("P2", "medium", s, f"Secret older than {MAX_SECRET_AGE} days",
                          f"The secret is {s.pipeline_secret_age_days} days old against a {MAX_SECRET_AGE}-day rotation limit.",
                          "rotate now, then remove it when federation is in place", "SOC 2 CC6.1 credential rotation",
                          {"age_days": s.pipeline_secret_age_days, "limit_days": MAX_SECRET_AGE}))
    if s.runner != "self-hosted":
        out.append(_f("P3", "medium", s, "Deployments run on a shared hosted runner",
                      "The client's tenant must not accept deployments from a runner it does not control.",
                      "scale-set runners inside the stamp's management subnet", "client change-control", {"runner": s.runner}))
    if not (s.approval_gate and s.image_scan):
        out.append(_f("P4", "medium", s, "Pipeline lacks an approval gate or image scan",
                      f"Approval gate: {s.approval_gate}; image scan: {s.image_scan}.",
                      "required reviewers on the production environment; scan step that fails on high severity",
                      "SOC 2 CC8.1 change management", {"approval_gate": s.approval_gate, "image_scan": s.image_scan}))
    for r in s.rbac:
        if r.role in {"Owner", "User Access Administrator"} and r.standing and r.scope == "subscription":
            out.append(_f("A1", "high", s, f"Standing {r.role} for {r.principal} on the subscription",
                          "A permanent subscription-wide owner defeats least privilege and just-in-time access.",
                          "make the assignment PIM-eligible with approval, or remove it", "SOC 2 CC6.3 least privilege",
                          {"principal": r.principal, "role": r.role, "scope": r.scope}))
        elif r.role in PRIVILEGED and r.standing and r.principal.startswith("user:"):
            out.append(_f("A2", "medium", s, f"Standing {r.role} held by a person ({r.principal})",
                          "People should hold privileged roles only when activated.", "PIM eligible assignment",
                          "SOC 2 CC6.3 least privilege", {"principal": r.principal, "role": r.role}))
    if not s.break_glass:
        out.append(_f("A3", "medium", s, "No break-glass account with an alert",
                      "If conditional access or PIM fails nobody can get in, and a break-glass use must page someone.",
                      "two cloud-only accounts excluded from conditional access, sign-in alert to on-call",
                      "operational readiness", {"break_glass": False}))
    if s.data_store_public:
        out.append(_f("N1", "high", s, f"{s.data_store} accepts traffic from the public network",
                      "Customer data is reachable without a private endpoint.",
                      "public_network_access_enabled = false and a private endpoint in the stamp subnet",
                      "SOC 2 CC6.6 network boundary", {"data_store": s.data_store}))
    if not s.cmk:
        out.append(_f("K1", "medium", s, "Data encrypted with a platform-managed key",
                      "The customer cannot revoke access by disabling their own key.",
                      "customer-managed key in the stamp's Key Vault", "customer key control", {"cmk": False}))
    if not s.purge_protection:
        out.append(_f("K2", "medium", s, f"Purge protection off on {s.key_vault}",
                      "A deleted key can be purged, which destroys the data it protects.",
                      "purge_protection_enabled = true", "key lifecycle", {"key_vault": s.key_vault}))
    if not s.zone_redundant:
        out.append(_f("D1", "medium", s, "Data store is not zone redundant",
                      f"{s.replication} keeps copies in one zone; a zone outage takes the stamp down.",
                      "ZRS or GZRS replication and zone-redundant compute", "availability objective", {"replication": s.replication}))
    if not s.dr_region or s.dr_region == s.region:
        out.append(_f("D2", "high", s, "No secondary region",
                      "Without a recovery region a regional outage has no recovery path.",
                      "secondary stamp in the paired region with geo-replicated storage", "disaster recovery",
                      {"region": s.region, "dr_region": s.dr_region}))
    elif PAIRS.get(s.region) != s.dr_region:
        out.append(_f("D3", "low", s, f"{s.dr_region} is not the paired region for {s.region}",
                      f"Azure pairs {s.region} with {PAIRS.get(s.region, 'a region we do not list')}; update ordering and residency may differ.",
                      "use the paired region, or document the exception", "disaster recovery",
                      {"region": s.region, "dr_region": s.dr_region}))
    if s.replication_lag_min > s.rpo_target_min:
        out.append(_f("D4", "high", s, "Replication lag is above the data-loss target",
                      f"Replication runs {s.replication_lag_min} min behind against an RPO target of {s.rpo_target_min} min.",
                      "continuous replication for the database; alert when lag passes half the target", "recovery point objective",
                      {"lag_min": s.replication_lag_min, "rpo_target_min": s.rpo_target_min}))
    if s.dr_steps and total_minutes(s) > s.rto_target_min:
        out.append(_f("D5", "high", s, "Recovery plan does not fit the recovery-time target",
                      f"The failover steps add up to {total_minutes(s)} min against an RTO target of {s.rto_target_min} min.",
                      "automate the slowest manual steps (see the drill)", "recovery time objective",
                      {"plan_min": total_minutes(s), "rto_target_min": s.rto_target_min}))
    if s.last_dr_test_days > MAX_DR_TEST_AGE:
        out.append(_f("D6", "medium", s, "Failover not tested recently",
                      f"The last failover test was {s.last_dr_test_days} days ago; the limit is {MAX_DR_TEST_AGE}.",
                      "scheduled failover test with the evidence attached", "disaster recovery testing",
                      {"days": s.last_dr_test_days, "limit_days": MAX_DR_TEST_AGE}))
    if not s.sentinel:
        out.append(_f("O1", "medium", s, "Logs do not reach the SIEM",
                      "Diagnostic settings for Key Vault, storage and sign-ins are not forwarded to Sentinel.",
                      "azurerm_monitor_diagnostic_setting to the shared Log Analytics workspace", "security monitoring", {"sentinel": False}))
    return out


def check_fleet(fleet: Fleet) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for s in fleet.stamps:
        out += check_stamp(s)
    by_sub: dict[str, list[Stamp]] = defaultdict(list)
    by_kv: dict[str, list[Stamp]] = defaultdict(list)
    by_store: dict[str, list[Stamp]] = defaultdict(list)
    for s in fleet.stamps:
        by_sub[s.subscription].append(s)
        by_kv[s.key_id].append(s)
        by_store[s.data_store].append(s)
    for label, rule, groups, ctl in (("subscription", "I1", by_sub, "customer isolation"),
                                     ("encryption key", "I3", by_kv, "customer key control"),
                                     ("data store", "I4", by_store, "customer isolation")):
        for key, members in groups.items():
            if len(members) > 1:
                names = ", ".join(m.customer for m in members)
                for m in members:
                    out.append(_f(rule, "high", m, f"Shares its {label} with another customer",
                                  f"{names} all use the same {label} ({key}).",
                                  f"give each customer its own {label}", ctl,
                                  {"shared_with": [x.customer for x in members if x is not m], label: key}))
    nets = [(s, ipaddress.ip_network(s.vnet_cidr, strict=False)) for s in fleet.stamps]
    for i, (a, na) in enumerate(nets):
        for b, nb in nets[i + 1:]:
            if na.overlaps(nb):
                for x, y in ((a, b), (b, a)):
                    out.append(_f("I2", "medium", x, f"Address space overlaps {y.customer}",
                                  f"{x.vnet_cidr} and {y.vnet_cidr} overlap, so the two networks can never be peered to shared services "
                                  "without translation.", "allocate each stamp a disjoint block from the address plan",
                                  "customer isolation", {"cidr": x.vnet_cidr, "overlaps": y.vnet_cidr}))
    out.sort(key=lambda f: (-SEV[f["severity"]], f["customer"], f["rule"]))
    return out


def summary(fleet: Fleet, findings: list[dict[str, Any]]) -> dict[str, Any]:
    per = {s.customer: [f for f in findings if f["customer"] == s.customer] for s in fleet.stamps}
    return {"stamps": len(fleet.stamps), "findings": len(findings),
            "high": sum(f["severity"] == "high" for f in findings),
            "clean": [c for c, fs in per.items() if not fs],
            "per_customer": {c: {"high": sum(f["severity"] == "high" for f in fs), "total": len(fs)} for c, fs in per.items()}}
