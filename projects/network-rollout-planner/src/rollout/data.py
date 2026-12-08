"""Three synthetic customer engagements. Names, addresses and notes are invented."""

from __future__ import annotations

import copy
import json


def _node(name, user=None, tags=(), ip="", kind="laptop"):
    return {"name": name, "user": user, "tags": list(tags), "role_tags": list(tags), "ip": ip, "kind": kind}


def _users(domain, spec):
    return {f"{u}@{domain}": {"groups": [g], "external": ext} for u, g, ext in spec}


def _laptops(domain, spec, base):
    return [_node(f"{u}-laptop", f"{u}@{domain}", ip=f"100.64.0.{base + i}") for i, (u, _, _) in enumerate(spec)]


_F = [("eng1", "group:eng", False), ("eng2", "group:eng", False), ("eng3", "group:eng", False),
      ("ops1", "group:ops", False), ("contractor1", "group:contractors", True)]
_C = [("sre1", "group:sre", False), ("sre2", "group:sre", False), ("dev1", "group:dev", False),
      ("dev2", "group:dev", False), ("auditor1", "group:auditors", True)]
_L = [("analyst1", "group:analysts", False), ("analyst2", "group:analysts", False), ("dba1", "group:dba", False),
      ("vendor1", "group:vendors", True)]

CUSTOMERS: dict[str, dict] = {
    "freightco": {
        "id": "freightco",
        "name": "Freight company, AWS",
        "blurb": "Greenfield rollout. One AWS VPC with an orders database, a staging API and web servers. Contractors must be kept off the database.",
        "guided": True,
        "env": {
            "users": _users("freightco.example", _F),
            "nodes": _laptops("freightco.example", _F, 11) + [
                _node("web-1", tags=["tag:web"], ip="100.64.1.1", kind="server"),
                _node("web-2", tags=["tag:web"], ip="100.64.1.2", kind="server"),
                _node("ci-runner", tags=["tag:ci"], ip="100.64.1.5", kind="server"),
                _node("aws-sr1", tags=["tag:router"], ip="100.64.2.1", kind="router"),
                _node("aws-sr2", tags=["tag:router"], ip="100.64.2.2", kind="router"),
            ],
            "networks": [{"id": "aws-vpc", "cidr": "10.20.0.0/16", "cloud": "aws"}],
            "hosts": {"orders-db": {"ip": "10.20.5.10", "network": "aws-vpc"},
                      "staging-api": {"ip": "10.20.9.4", "network": "aws-vpc"}},
            "routers": {"aws-sr1": {"network": "aws-vpc", "advertise": [], "approved": []},
                        "aws-sr2": {"network": "aws-vpc", "advertise": [], "approved": []}},
        },
        "notes": [
            {"id": "n1", "who": "customer", "text": "Our orders database lives in one AWS VPC. Every engineer needs Postgres from their laptop."},
            {"id": "n2", "who": "customer", "text": "Contractors only need the staging API on 8443. They must never reach the orders database."},
            {"id": "n3", "who": "customer", "text": "Ops people SSH and use HTTPS on the two web servers."},
            {"id": "n4", "who": "customer", "text": "The CI runner runs migrations against the orders database."},
            {"id": "n5", "who": "se", "text": "Two subnet routers in different availability zones, so one can fail."},
            {"id": "n6", "who": "customer", "kind": "question", "text": "Does the security team need to sign off the contractor access before go-live?"},
        ],
        "requirements": """allow group:eng -> orders-db:5432 [n1]
allow group:contractors -> staging-api:8443 [n2]
deny group:contractors -> orders-db:5432 [n2]
allow group:ops -> tag:web:22,443 [n3]
allow tag:ci -> orders-db:5432 [n4]""",
        "current_policy": None,
    },
    "clinicco": {
        "id": "clinicco",
        "name": "Clinic software vendor, GCP + Kubernetes",
        "blurb": "Greenfield rollout. A GKE cluster API reached through an in-cluster proxy node and a Grafana host in a GCP VPC behind one subnet router. External auditors need Grafana only.",
        "guided": False,
        "env": {
            "users": _users("clinicco.example", _C),
            "nodes": _laptops("clinicco.example", _C, 11) + [
                _node("gke-api-proxy", tags=["tag:k8s-api"], ip="100.64.1.10", kind="k8s"),
                _node("gcp-sr1", tags=["tag:router"], ip="100.64.2.1", kind="router"),
            ],
            "networks": [{"id": "gcp-vpc", "cidr": "10.30.0.0/16", "cloud": "gcp"}],
            "hosts": {"grafana": {"ip": "10.30.4.20", "network": "gcp-vpc"}},
            "routers": {"gcp-sr1": {"network": "gcp-vpc", "advertise": [], "approved": []}},
        },
        "notes": [
            {"id": "n1", "who": "customer", "text": "SREs and developers run kubectl against the GKE API. The operator already exposes it as one mesh device."},
            {"id": "n2", "who": "customer", "text": "Grafana runs on a VM in our GCP VPC. SREs need port 3000."},
            {"id": "n3", "who": "customer", "text": "External auditors may see Grafana dashboards but must never get to the cluster API."},
            {"id": "n4", "who": "customer", "kind": "question", "text": "Do developers also want a way out through an exit node when travelling?"},
        ],
        "requirements": """allow group:sre -> tag:k8s-api:443 [n1]
allow group:dev -> tag:k8s-api:443 [n1]
allow group:sre -> grafana:3000 [n2]
allow group:auditors -> grafana:3000 [n3]
deny group:auditors -> tag:k8s-api:443 [n3]""",
        "current_policy": None,
    },
    "ledgerco": {
        "id": "ledgerco",
        "name": "Ledger software company, Azure + data centre (broken)",
        "blurb": "A rollout that does not work. Analysts cannot reach the SQL server, the DBA cannot reach the message queue, and a vendor group has a wildcard rule from a migration.",
        "guided": True,
        "env": {
            "users": _users("ledgerco.example", _L),
            "nodes": _laptops("ledgerco.example", _L, 11) + [
                _node("az-sr1", tags=["tag:router"], ip="100.64.2.1", kind="router"),
                _node("dc-sr1", tags=["tag:router"], ip="100.64.2.2", kind="router"),
            ],
            "networks": [{"id": "az-vnet", "cidr": "10.40.0.0/16", "cloud": "azure"},
                         {"id": "dc", "cidr": "10.40.0.0/22", "cloud": "onprem"}],
            "hosts": {"ledger-sql": {"ip": "10.40.2.15", "network": "az-vnet"},
                      "legacy-mq": {"ip": "10.40.1.20", "network": "dc"}},
            "routers": {"az-sr1": {"network": "az-vnet", "advertise": ["10.40.0.0/16"], "approved": []},
                        "dc-sr1": {"network": "dc", "advertise": ["10.40.0.0/22"], "approved": ["10.40.0.0/22"]}},
        },
        "notes": [
            {"id": "n1", "who": "customer", "text": "Analysts query the ledger SQL server in Azure on 1433."},
            {"id": "n2", "who": "customer", "text": "The DBA also needs 1433, and the message queue in our data centre on 5672."},
            {"id": "n3", "who": "customer", "text": "Vendors must not reach anything in either network. We opened it up during the migration and forgot."},
            {"id": "n4", "who": "customer", "text": "Nothing works from the laptops since Friday, although the routers show as connected."},
            {"id": "n5", "who": "customer", "kind": "question", "text": "The data centre and the Azure VNet use the same 10.40 addresses in places. Can both stay?"},
        ],
        "requirements": """allow group:analysts -> ledger-sql:1433 [n1]
allow group:dba -> ledger-sql:1433 [n2]
allow group:dba -> legacy-mq:5672 [n2]
deny group:vendors -> ledger-sql:1433 [n3]
deny group:vendors -> legacy-mq:5672 [n3]""",
        "current_policy": {
            "groups": {"group:analysts": ["analyst1@ledgerco.example", "analyst2@ledgerco.example"],
                       "group:dba": ["dba1@ledgerco.example"], "group:vendors": ["vendor1@ledgerco.example"]},
            "tagOwners": {"tag:router": ["autogroup:admin"]},
            "hosts": {"ledger-sql": "10.40.2.15/32", "legacy-mq": "10.40.1.20/32"},
            "acls": [
                {"action": "accept", "src": ["group:analysts", "group:dba"], "dst": ["ledger-sql:1433"]},
                {"action": "accept", "src": ["group:dba"], "dst": ["legacy-mq:5671"]},
                {"action": "accept", "src": ["group:vendors"], "dst": ["*:*"]},
            ],
            "autoApprovers": {"routes": {}},
        },
    },
}


def get(cid: str) -> dict:
    c = copy.deepcopy(CUSTOMERS[cid])
    c["env"]["notes"] = c["notes"]
    return c


def policy_text(p: dict | None) -> str:
    return json.dumps(p, indent=2) if p else ""
