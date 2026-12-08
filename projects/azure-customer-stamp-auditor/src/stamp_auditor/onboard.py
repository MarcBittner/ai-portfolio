"""Stamp a new customer: next free address block, own subscription, own key and store, then re-check."""

from __future__ import annotations

import ipaddress
import re
from typing import Any

from . import checks
from .fleet import PAIRS, Fleet, Stamp, clean_stamp

PLAN = ipaddress.ip_network("10.20.0.0/16")


class OnboardError(ValueError):
    pass


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def next_block(fleet: Fleet, prefix: int = 22) -> str:
    used = [ipaddress.ip_network(s.vnet_cidr, strict=False) for s in fleet.stamps]
    for cand in PLAN.subnets(new_prefix=prefix):
        if not any(cand.overlaps(u) for u in used):
            return str(cand)
    raise OnboardError("address plan exhausted")


def render_terraform(s: Stamp) -> str:
    n = slug(s.customer)
    return f'''module "stamp_{n.replace('-', '_')}" {{
  source                  = "./modules/customer-stamp"
  customer                = "{s.customer}"
  subscription_id         = "{s.subscription}"
  primary_region          = "{s.region}"
  secondary_region        = "{s.dr_region}"
  vnet_cidr               = "{s.vnet_cidr}"
  key_vault_name          = "{s.key_vault}"
  customer_managed_key    = true
  purge_protection        = true
  public_network_access   = false
  storage_replication     = "{s.replication}"
  pipeline_identity       = "federated"
  jit_roles               = ["Contributor"]
  break_glass_alert       = true
  diagnostics_to_sentinel = true
}}
'''


def onboard(fleet: Fleet, customer: str, region: str) -> dict[str, Any]:
    customer = customer.strip()
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9 ]{1,40}", customer):
        raise OnboardError("customer name: 2-41 letters, digits or spaces, starting with a letter")
    if region not in PAIRS:
        raise OnboardError(f"region must be one of {', '.join(sorted(PAIRS))}")
    if any(slug(s.customer) == slug(customer) for s in fleet.stamps):
        raise OnboardError("a stamp for this customer already exists")
    nums = [int(m.group()) for s in fleet.stamps if (m := re.search(r"\d+$", s.subscription))]
    nxt = max(nums, default=1000) + 1
    stamp = Stamp(**clean_stamp(customer, f"sub-{nxt}", region, next_block(fleet)))
    after = Fleet(stamps=[*fleet.stamps, stamp])
    mine = [f for f in checks.check_fleet(after) if f["customer"] == customer]
    return {"stamp": stamp.model_dump(), "terraform": render_terraform(stamp), "findings": mine,
            "isolated": not mine, "fleet": after.model_dump()}
