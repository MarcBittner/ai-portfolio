"""Three fictional customer environments, their systems, and the faults that can be injected."""

import copy

SITES = {
    "cloud": {
        "label": "Cloud: customer's own VPC",
        "customer": "Northwind Freight (fictional)",
        "data_path": ("Agent and customer systems sit in the sa"
                      "me private network."),
        "runtime": "kubernetes",
        "egress": ["llm-gateway", "idp", "crm", "warehouse", "tickets"],
        "model_endpoint": "llm-gateway",
    },
    "onprem": {
        "label": "On-premises: no internet egress",
        "customer": "Alder Valley Utilities (fictional)",
        "data_path": ("Everything, the model included, runs on "
                      "the customer's servers."),
        "runtime": "compose",
        "egress": ["local-model", "idp", "crm", "warehouse", "tickets"],
        "model_endpoint": "local-model",
    },
    "hybrid": {
        "label": "Hybrid: agent in cloud, data on-site",
        "customer": "Brightline Clinics Supply (fictional)",
        "data_path": ("The agent reaches on-site CRM and wareho"
                      "use over a private link the customer controls."),
        "runtime": "kubernetes",
        "egress": ["llm-gateway", "idp", "crm", "warehouse", "tickets"],
        "model_endpoint": "llm-gateway",
    },
}

BASE_CONFIG = {
    "trusted_kids": ["k1"],
    "idp_signing_kid": "k1",
    "idp_groups_claim": "groups",
    "groups_claim": "groups",
    "crm_id_field": "account_id",
    "crm_expects_field": "account_id",
    "warehouse_timeout_ms": 3000,
    "warehouse_latency_ms": 800,
    "max_steps": 6,
    "tool_result_limit": 2000,
}

CRM = {"ACME-7": {"name": "Cedar Grove Foods", "tier": "gold", "open_order": "SO-4411"}}
WAREHOUSE = {"SO-4411": {"status": "held at dock 3", "reason": "address mismatch", "days_late": 4}}

TASK = "Customer ACME-7 says their order is late. Find out why and open a ticket."


def site_config(site: str) -> dict:
    cfg = copy.deepcopy(BASE_CONFIG)
    cfg["egress"] = list(SITES[site]["egress"])
    cfg["model_endpoint"] = SITES[site]["model_endpoint"]
    return cfg


# Each fault is a change the customer made, or a setting we shipped wrong.
FAULTS = {
    "key_rotation": {"layer": "identity", "title": "IdP rotated its signing key",
                     "change": {"idp_signing_kid": "k2"}},
    "claim_rename": {"layer": "identity", "title": "IdP renamed the groups claim",
                     "change": {"idp_groups_claim": "roles"}},
    "egress_block": {"layer": "infrastructure", "title": "Firewall dropped the model endpoint",
                     "change": {"egress_remove": "model"}},
    "schema_drift": {"layer": "integration", "title": "CRM renamed a request field",
                     "change": {"crm_expects_field": "accountId"}},
    "slow_warehouse": {"layer": "integration", "title": "Warehouse query got slow",
                       "change": {"warehouse_latency_ms": 5200}},
    "step_budget": {"layer": "orchestration", "title": "Step limit shipped too low",
                    "change": {"max_steps": 2}},
    "truncation": {"layer": "ai", "title": "Tool results cut before the model reads them",
                   "change": {"tool_result_limit": 40}},
    # Deliberately has no diagnosis rule: the desk must say it does not know.
    "ticket_quota": {"layer": "unknown", "title": "Ticket system rejects writes (unplanned)",
                     "change": {"tickets_error": "HTTP 507 storage quota exceeded"}},
}


def apply_fault(cfg: dict, fault: str) -> dict:
    cfg = copy.deepcopy(cfg)
    for key, value in FAULTS[fault]["change"].items():
        if key == "egress_remove":
            cfg["egress"].remove(cfg["model_endpoint"])
        else:
            cfg[key] = value
    return cfg
