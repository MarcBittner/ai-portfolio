"""Stamp model and the fictional sample fleet. A stamp is one customer's isolated Azure environment."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class Rbac(BaseModel):
    principal: str
    role: str
    scope: str = "resource-group"
    standing: bool = True


class Step(BaseModel):
    name: str
    minutes: int = Field(ge=0, le=2000)
    automated: bool = False
    automation_saves: int = Field(default=0, ge=0, le=2000)


class Stamp(BaseModel):
    customer: str
    subscription: str
    region: str
    dr_region: str = ""
    vnet_cidr: str
    key_vault: str
    key_id: str
    cmk: bool = True
    purge_protection: bool = True
    data_store_public: bool = False
    data_store: str
    replication: str = "GZRS"
    zone_redundant: bool = True
    replication_lag_min: int = Field(default=5, ge=0)
    rpo_target_min: int = Field(default=15, ge=1)
    rto_target_min: int = Field(default=120, ge=1)
    last_dr_test_days: int = Field(default=30, ge=0)
    pipeline_auth: str = "oidc"
    pipeline_secret_age_days: int = Field(default=0, ge=0)
    runner: str = "self-hosted"
    approval_gate: bool = True
    image_scan: bool = True
    sentinel: bool = True
    break_glass: bool = True
    rbac: list[Rbac] = []
    dr_steps: list[Step] = []


class Fleet(BaseModel):
    stamps: list[Stamp] = Field(min_length=1, max_length=40)


PAIRS = {"eastus2": "centralus", "centralus": "eastus2", "westus3": "eastus2", "southcentralus": "northcentralus",
         "northcentralus": "southcentralus", "eastus": "westus"}

STEPS = [
    Step(name="declare failover, freeze deploys", minutes=10),
    Step(name="promote database replica in the secondary region", minutes=25, automated=True, automation_saves=0),
    Step(name="fail over storage account", minutes=30),
    Step(name="re-point private DNS and Front Door origin", minutes=15, automated=True),
    Step(name="rotate workload identity federation to secondary cluster", minutes=20),
    Step(name="smoke test and release traffic", minutes=15),
]


def clean_stamp(customer: str, subscription: str, region: str, cidr: str, kv_suffix: str = "") -> dict[str, Any]:
    slug = customer.lower().replace(" ", "-")
    return Stamp(
        customer=customer, subscription=subscription, region=region, dr_region=PAIRS.get(region, "centralus"),
        vnet_cidr=cidr, key_vault=f"kv-{slug}{kv_suffix}", key_id=f"https://kv-{slug}{kv_suffix}.vault.azure.net/keys/cmk-data/1",
        data_store=f"st{slug.replace('-', '')}data", dr_steps=[s.model_copy() for s in STEPS],
        rbac=[Rbac(principal="grp-platform-oncall", role="Contributor", scope="resource-group", standing=False),
              Rbac(principal="sp-deploy-oidc", role="Contributor", scope="resource-group", standing=True)],
    ).model_dump()


def sample_fleet() -> dict[str, Any]:
    alder = clean_stamp("Alder Health", "sub-1001", "eastus2", "10.20.0.0/22")
    alder.update(pipeline_auth="client_secret", pipeline_secret_age_days=214, sentinel=False)
    birch = clean_stamp("Birch Medical", "sub-1002", "eastus2", "10.20.4.0/22")
    birch["rbac"].append({"principal": "user:j.ortega", "role": "Owner", "scope": "subscription", "standing": True})
    cedar = clean_stamp("Cedar Care", "sub-1003", "centralus", "10.20.8.0/22")
    cedar.update(key_vault=birch["key_vault"], key_id=birch["key_id"], data_store_public=True)
    dune = clean_stamp("Dune Hospitals", "sub-1004", "westus3", "10.20.2.0/23")
    dune.update(replication="LRS", zone_redundant=False, replication_lag_min=45, last_dr_test_days=240)
    dune["dr_steps"] = [{"name": "restore from backup into new region", "minutes": 95},
                        {"name": "rebuild private endpoints and DNS", "minutes": 40, "automated": False, "automation_saves": 30},
                        {"name": "rotate secrets by hand", "minutes": 35, "automation_saves": 25},
                        {"name": "smoke test and release traffic", "minutes": 20}]
    elm = clean_stamp("Elm Health", "sub-1005", "eastus2", "10.20.12.0/22")
    return {"stamps": [alder, birch, cedar, dune, elm]}
