"""Three fictional customers: discovery notes, team structure, recorded agent sessions, logs, weekly metrics."""
from __future__ import annotations

from typing import Any

PROVIDER = "api.llm-provider.example"


def _events(c: str, gw: str, reg: str, good: int, tls_fail: int, direct: int) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for i in range(good + tls_fail + direct):
        kind = "good" if i < good else "tls" if i < good + tls_fail else "direct"
        out.append({
            "id": f"{c[:2].upper()}-{i + 1:02d}",
            "workspace": f"ws-{c}-{(i % 7) + 1}",
            "dest": PROVIDER if kind == "direct" else (reg if i % 5 == 4 else gw),
            "cred_src": "env" if kind == "direct" else "vault",
            "tls_ok": kind != "tls",
            "audited": kind != "direct",
        })
    return out


CUSTOMERS: dict[str, dict[str, Any]] = {
    "larch": {
        "id": "larch", "name": "Larch Bank",
        "tagline": "Regulated bank on AWS EKS, no direct internet from workspaces",
        "domain": "larch.internal", "gateway": "agents.larch.internal", "registry": "mirror.larch.internal",
        "teams": [{"name": "Platform engineering", "devs": 14, "kind": "platform"},
                  {"name": "Payments", "devs": 60, "kind": "product"},
                  {"name": "Risk analytics", "devs": 35, "kind": "data"}],
        "notes": [
            {"id": "L1", "who": "CISO", "date": "2026-11-03",
             "text": "We run everything on AWS in EKS, provisioned with Terraform. Workspaces are air-gapped: "
                     "there is no direct internet from any developer environment. We must satisfy SOC 2 "
                     "and DORA, and the regulator will ask who ran which agent and what it touched."},
            {"id": "L2", "who": "Platform lead", "date": "2026-11-05",
             "text": "Sign-in is Okta over SAML with SCIM for groups. A TLS-inspecting proxy sits on the only path "
                     "out, so every client needs our corporate CA. Internal names resolve through "
                     "split-horizon DNS and developers on the VPN cannot see the private zone."},
            {"id": "L3", "who": "Engineering manager", "date": "2026-11-10",
             "text": "Agents may open pull requests but a human must approve every merge. Production deploys need "
                     "sign-off from two people. Today we have no agents in workspaces, so there is no audit trail yet "
                     "and nothing to compare."},
            {"id": "L4", "who": "Platform lead", "date": "2026-11-12",
             "text": "We run two regions for disaster recovery and want the same stack in both. Provider keys must "
                     "live in Secrets Manager, never on a developer machine."},
        ],
        "events": _events("larch", "agents.larch.internal", "mirror.larch.internal", 20, 0, 0),
        "logs": [
            "2026-11-20T09:01:11Z gateway INFO session started ws-larch-1 via agents.larch.internal",
            "2026-11-20T09:01:12Z gateway INFO policy allow dest=mirror.larch.internal",
            "2026-11-20T09:03:40Z gateway INFO audit record written s3://larch-agent-audit/2026/11/20",
            "2026-11-20T09:07:02Z gateway INFO approval requested merge pr=4411 approver=human",
        ],
        "metrics": [
            {"week": w, "workspaces": n, "sessions": s, "via_gateway": 100, "denials": d, "approval_wait_h": a}
            for w, n, s, d, a in [(1, 6, 14, 1, 5), (2, 11, 41, 2, 6), (3, 19, 88, 3, 6), (4, 26, 140, 3, 7),
                                  (5, 38, 215, 4, 7), (6, 47, 301, 4, 8), (7, 58, 410, 5, 8), (8, 66, 520, 5, 8)]
        ],
    },
    "tern": {
        "id": "tern", "name": "Tern Logistics",
        "tagline": "Logistics firm on Azure AKS, agents already running on personal keys",
        "domain": "tern.example", "gateway": "agents.tern.example", "registry": "registry.tern.example",
        "teams": [{"name": "Cloud platform", "devs": 9, "kind": "platform"},
                  {"name": "Routing", "devs": 42, "kind": "product"},
                  {"name": "Warehouse systems", "devs": 28, "kind": "product"}],
        "notes": [
            {"id": "T1", "who": "VP Engineering", "date": "2026-11-04",
             "text": "We are on Azure with AKS and use Terraform for the platform. Developers already use coding "
                     "agents and many pasted their personal API keys into environment variables. We have ISO 27001 "
                     "certification and an audit in the spring."},
            {"id": "T2", "who": "Security architect", "date": "2026-11-06",
             "text": "Our proxy is a TLS-inspecting one and workspace images do not carry its corporate CA. Sign-in is "
                     "Entra ID. I cannot see what the agents did: there is no audit log, no session log at all."},
            {"id": "T3", "who": "Cloud platform lead", "date": "2026-11-09",
             "text": "Internal hostnames only resolve inside the VNet because we use private DNS. Agents may open "
                     "pull requests but a human has to approve the merge."},
            {"id": "T4", "who": "Cloud platform lead", "date": "2026-11-18",
             "text": "Since the proxy rollout last week the gateway pilot fails for many people, so they went back to "
                     "calling the provider directly with their own keys."},
        ],
        "events": _events("tern", "agents.tern.example", "registry.tern.example", 10, 8, 6),
        "logs": [
            "2026-11-19T08:10:02Z ws-tern-3 agent ERROR POST https://agents.tern.example/v1/run: "
            "x509: certificate signed by unknown authority",
            "2026-11-19T08:10:05Z ws-tern-3 agent ERROR retry 2/3 x509: certificate signed by unknown authority",
            "2026-11-19T08:12:41Z ws-tern-5 agent WARN falling back to ANTHROPIC_API_KEY from environment",
            "2026-11-19T08:12:42Z ws-tern-5 agent INFO POST https://api.llm-provider.example/v1/messages 200",
            "2026-11-19T08:15:10Z ws-tern-1 agent ERROR POST https://agents.tern.example/v1/run: "
            "x509: certificate signed by unknown authority",
            "2026-11-19T08:21:33Z ws-tern-2 agent INFO session via agents.tern.example ok",
        ],
        "metrics": [
            {"week": w, "workspaces": n, "sessions": s, "via_gateway": g, "denials": d, "approval_wait_h": a}
            for w, n, s, g, d, a in [(1, 5, 12, 100, 2, 5), (2, 9, 30, 96, 3, 5), (3, 14, 52, 91, 6, 6),
                                     (4, 15, 55, 58, 19, 6), (5, 15, 49, 41, 27, 6), (6, 14, 44, 38, 31, 7),
                                     (7, 13, 40, 35, 34, 7), (8, 12, 38, 31, 36, 7)]
        ],
    },
    "quill": {
        "id": "quill", "name": "Quill Games",
        "tagline": "Game studio on AWS EKS, rollout stalled behind approvals",
        "domain": "quill.example", "gateway": "agents.quill.example", "registry": "mirror.quill.example",
        "teams": [{"name": "Platform", "devs": 6, "kind": "platform"},
                  {"name": "Live services", "devs": 24, "kind": "product"},
                  {"name": "Tools", "devs": 10, "kind": "data"}],
        "notes": [
            {"id": "Q1", "who": "Head of platform", "date": "2026-11-02",
             "text": "We are a small team on AWS running EKS with Terraform. Sign-in is Okta. Developers reach the "
                     "cluster over Tailscale and we watch the cloud bill closely with FinOps reviews."},
            {"id": "Q2", "who": "Engineering manager", "date": "2026-11-07",
             "text": "A human must approve every agent action that merges or deploys, and one manager approves all of "
                     "them. We do not have an audit trail of agent sessions at the moment."},
            {"id": "Q3", "who": "Head of platform", "date": "2026-11-21",
             "text": "Everyone loved the first two weeks. Now people say waiting for approval takes longer than doing "
                     "the work by hand."},
        ],
        "events": _events("quill", "agents.quill.example", "mirror.quill.example", 18, 0, 0),
        "logs": [
            "2026-11-25T10:00:00Z gateway INFO session started ws-quill-2 via agents.quill.example",
            "2026-11-25T10:04:10Z gateway INFO approval requested merge pr=902 approver=mgr-1 queued",
            "2026-11-25T10:05:00Z gateway INFO audit record written",
        ],
        "metrics": [
            {"week": w, "workspaces": n, "sessions": s, "via_gateway": 100, "denials": d, "approval_wait_h": a}
            for w, n, s, d, a in [(1, 4, 20, 1, 3), (2, 9, 55, 1, 4), (3, 13, 80, 2, 9), (4, 14, 84, 2, 18),
                                  (5, 14, 83, 2, 27), (6, 14, 81, 3, 36), (7, 13, 78, 3, 41), (8, 13, 76, 3, 44)]
        ],
    },
}


def get_customer(cid: str) -> dict[str, Any]:
    return CUSTOMERS[cid]


def customer_summary(c: dict[str, Any]) -> dict[str, Any]:
    return {"id": c["id"], "name": c["name"], "tagline": c["tagline"],
            "devs": sum(t["devs"] for t in c["teams"])}
