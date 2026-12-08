"""The investigator: orders hypotheses from the symptom, runs one read-only tool per hypothesis, stops at the first
one the evidence supports and keeps every rejected one in the trace. Code decides; the model only phrases."""

from __future__ import annotations

from . import controls, tools
from .fixtures import Incident

CAUSES = {
    "check_security_group": ("security_group_missing_ingress", "DbSecurityGroup", "platform"),
    "check_nacl": ("nacl_blocks_ephemeral_return", "PublicNaclEgress100", "platform"),
    "check_tls": ("tls_certificate_expired", "ApiCertificate", "platform"),
    "check_mtu": ("pmtud_blackhole_vpn", "BankVpn", "partner"),
    "check_dns": ("stale_dns_record", "LedgerRecord", "platform"),
    "check_waf": ("waf_blocks_partner", "ApiWebAcl", "platform"),
}
TITLES = {
    "security_group_missing_ingress": "Database security group has no ingress from the app tier",
    "nacl_blocks_ephemeral_return": "Network ACL drops return traffic on ephemeral ports",
    "tls_certificate_expired": "Public API certificate has expired",
    "pmtud_blackhole_vpn": "Path MTU discovery is blackholed on the bank VPN",
    "stale_dns_record": "Private DNS record points at the replaced load balancer",
    "waf_blocks_partner": "WAF managed rule blocks the partner's callbacks",
}
OWNER_LABEL = {"platform": "ours (our stacks)", "partner": "the partner's network", "none": "no fault"}


def locator(cause: str, facts: dict) -> str:
    return {"security_group_missing_ingress": f"tcp/{facts.get('port')}", "nacl_blocks_ephemeral_return": facts.get("eni", ""),
            "tls_certificate_expired": facts.get("domain", ""), "pmtud_blackhole_vpn": f"mtu {facts.get('mtu')}",
            "stale_dns_record": facts.get("answer", ""), "waf_blocks_partner": facts.get("ip", "")}[cause]


def investigate(inc: Incident) -> dict:
    steps: list[dict] = []
    finding = None
    for n, name in enumerate(tools.ORDER[inc.symptom_kind], 1):
        r = tools.CHECKS[name](inc)
        steps.append({"n": n, "tool": name, "hypothesis": r.hypothesis, "result": "supported" if r.supported else "rejected",
                      "summary": r.summary, "refs": r.refs})
        if r.supported:
            cause, resource, owner = CAUSES[name]
            finding = {"id": f"{inc.id}:F1", "cause": cause, "title": TITLES[cause], "resource": resource, "owner": owner,
                       "locator": locator(cause, r.facts), "facts": r.facts, "evidence": r.refs, "confidence": "high"}
            break
    verdict = {"fault_found": finding is not None, "owner": finding["owner"] if finding else "none",
               "owner_label": OWNER_LABEL[finding["owner"] if finding else "none"], "tests_run": len(steps),
               "hypotheses_rejected": sum(1 for s in steps if s["result"] == "rejected")}
    return {"incident": inc.id, "title": inc.title, "symptom": inc.lines("symptom")[0], "steps": steps,
            "findings": [finding] if finding else [], "verdict": verdict,
            "controls": controls.for_cause(finding["cause"]) if finding else []}


def all_supported(inc: Incident) -> list[str]:
    return [n for n, f in tools.CHECKS.items() if f(inc).supported]
