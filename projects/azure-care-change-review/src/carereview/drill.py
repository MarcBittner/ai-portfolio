"""Loses the primary region on paper. Minutes are planning assumptions, not measurements."""

from .terraform import block, of

JOURNEYS = (
    ("A Care Advocate opens a member's care plan", ("front door", "care API", "secrets", "care plan database"), 90, 5),
    ("A nurse opens a member's medical records", ("front door", "care API", "secrets", "records storage"), 240, 15),
)


def _regions(rs, kind) -> set:
    return set().union(*(r.regions for r in of(rs, kind)))


def components(rs) -> dict[str, dict]:
    """rto and rpo in minutes; None means the service stays down until the region returns."""

    def part(rto, rpo, how):
        return {"rto": rto, "rpo": rpo, "how": how}

    out = {}
    if "secondary" in _regions(rs, "azurerm_cdn_frontdoor_origin"):
        probes = [block(g.body, "health_probe") for g in of(rs, "azurerm_cdn_frontdoor_origin_group")]
        out["front door"] = part(2, 0, "health probe moves traffic to the second region") if any(probes) else part(30, 0, "no health probe: an engineer moves traffic by hand")
    else:
        out["front door"] = part(120, 0, "no origin in the second region: add one with Terraform")

    if "secondary" in _regions(rs, "azurerm_linux_web_app"):
        out["care API"] = part(0, 0, "already running in the second region")
    else:
        out["care API"] = part(120, 0, "not deployed in the second region: build it with Terraform during the outage")

    if "secondary" in _regions(rs, "azurerm_key_vault"):
        out["secrets"] = part(0, 0, "a Key Vault already exists in the second region")
    else:
        out["secrets"] = part(60, 0, "no Key Vault in the second region: create it and reload secrets")

    groups = of(rs, "azurerm_mssql_failover_group")
    if groups and "secondary" in _regions(rs, "azurerm_mssql_server"):
        policy = block(groups[0].body, "read_write_endpoint_failover_policy")
        if policy.get("mode") == "Automatic":
            grace = policy.get("grace_minutes")
            grace = grace if isinstance(grace, int) else 60
            out["care plan database"] = part(grace, 1, f"failover group switches by itself after {grace} minutes")
        else:
            out["care plan database"] = part(105, 1, "manual failover: page, decide, switch")
    else:
        out["care plan database"] = part(720, 60, "no failover group: restore from a geo-backup")

    accounts = of(rs, "azurerm_storage_account")
    kind = accounts[0].body.get("account_replication_type") if accounts else None
    if kind in ("GRS", "GZRS", "RAGRS", "RAGZRS"):
        out["records storage"] = part(60, 15, f"{kind} copy exists in another region: fail the account over")
    else:
        out["records storage"] = part(None, None, f"{kind or 'no'} replication keeps no copy outside the region")
    return out


def _worst(values):
    return None if any(v is None for v in values) else max(values)


def run(rs) -> dict:
    parts = components(rs)
    journeys = []
    for title, needs, rto_target, rpo_target in JOURNEYS:
        rto = _worst([parts[n]["rto"] for n in needs])
        rpo = _worst([parts[n]["rpo"] for n in needs])
        journeys.append({
            "title": title,
            "rto": rto,
            "rpo": rpo,
            "rto_target": rto_target,
            "rpo_target": rpo_target,
            "met": rto is not None and rpo is not None and rto <= rto_target and rpo <= rpo_target,
            "steps": [{"part": n, **parts[n]} for n in needs],
        })
    return {"journeys": journeys, "parts": parts}
