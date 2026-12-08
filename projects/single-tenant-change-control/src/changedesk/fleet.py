"""Synthetic single-tenant fleet. Every tenant, cell, key and endpoint is made up."""

BOUNDARY_SUFFIX = ".gov-boundary.example"

CELLS = {
    "cell-us-1": {"region": "us-east-1", "partition": "commercial", "residency": "us", "ring": 1},
    "cell-us-2": {"region": "us-west-2", "partition": "commercial", "residency": "us", "ring": 2},
    "cell-eu-1": {"region": "eu-central-1", "partition": "commercial", "residency": "eu", "ring": 2},
    "cell-gov-1": {"region": "us-gov-west-1", "partition": "gov", "residency": "us", "ring": 3},
}

REGIONS = {
    "us-east-1": ("commercial", "us"), "us-east-2": ("commercial", "us"), "us-west-2": ("commercial", "us"),
    "eu-central-1": ("commercial", "eu"), "eu-west-1": ("commercial", "eu"),
    "us-gov-west-1": ("gov", "us"), "us-gov-east-1": ("gov", "us"),
}


def _tenant(name, cell, seats, window, **extra):
    base = {"name": name, "cell": cell, "seats": seats, "window": window, "kms_key": f"kms/{name}",
            "network": f"vpc/{name}", "peerings": [], "ip_allowlist": ["198.51.100.0/24"], "sso": "password",
            "private_link": False, "dr_region": None, "rate_limit_rps": 100, "log_sink": None}
    return {**base, **extra}


TENANTS = {t["name"]: t for t in [
    _tenant("acme-robotics", "cell-us-1", 1200, "Sun 02:00 UTC"),
    _tenant("northwind-bank", "cell-eu-1", 5400, "Sat 23:00 UTC", sso="saml", private_link=True, dr_region="eu-west-1"),
    _tenant("harbor-health", "cell-us-2", 800, "Wed 07:00 UTC", dr_region="us-east-2"),
    _tenant("orbital-agency", "cell-gov-1", 2100, "Sun 06:00 UTC", sso="saml", dr_region="us-gov-east-1"),
    _tenant("county-records", "cell-gov-1", 300, "Fri 05:00 UTC", sso="saml"),
    _tenant("lumen-games", "cell-us-1", 450, "Tue 09:00 UTC", rate_limit_rps=300),
]}
