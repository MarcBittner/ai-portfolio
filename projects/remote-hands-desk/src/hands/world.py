"""Invented sites, racks, hardware, spares and provider tickets."""

SITES = {
    "harbour": {"name": "Harbour hall", "utc_offset": 0, "open": "08:00", "close": "16:30", "provider": "Bluewire Hands"},
    "ridge": {"name": "Ridge hall", "utc_offset": -5, "open": "09:30", "close": "16:00", "provider": "Northgate Onsite"},
}

# amps is the breaker rating of one feed; each rack has an A and a B feed at 230 V
RACKS = {
    "H-R12": {"site": "harbour", "units": 42, "amps": 16},
    "H-R14": {"site": "harbour", "units": 42, "amps": 16},
    "N-R03": {"site": "ridge", "units": 42, "amps": 32},
}


def _s(asset, rack, u, height, watts, role, serial, in_service=True):
    return {"asset": asset, "rack": rack, "u": u, "height": height, "watts": watts, "role": role, "serial": serial, "in_service": in_service}


SERVERS = [
    _s("gw-01", "H-R12", 10, 1, 450, "order gateway", "SVR-4K19A"),
    _s("gw-02", "H-R12", 12, 1, 450, "order gateway, standby", "SVR-4K22C", False),
    _s("md-01", "H-R12", 20, 2, 700, "market data capture", "SVR-7Q03F"),
    _s("sw-01", "H-R12", 40, 1, 350, "top of rack switch", "NSW-1180B"),
    _s("calc-01", "H-R14", 4, 2, 900, "research compute", "SVR-9T55D"),
    _s("calc-02", "H-R14", 6, 2, 900, "research compute", "SVR-9T56E"),
    _s("old-07", "H-R14", 30, 2, 600, "retired log store", "SVR-1B07Z", False),
    _s("gw-11", "N-R03", 8, 1, 450, "order gateway", "SVR-5M11K"),
    _s("md-11", "N-R03", 14, 2, 700, "market data capture", "SVR-7Q41H"),
]

SPARES = {
    "harbour": {"PSU": ["PSU-88121", "PSU-88122"], "NIC": [], "SSD": ["SSD-30417"]},
    "ridge": {"PSU": [], "NIC": ["NIC-55090"], "SSD": ["SSD-30552", "SSD-30553"]},
}

LEAD_DAYS = {"PSU": 3, "NIC": 6, "SSD": 2}

NEW_SERVERS = {
    "std-1u": {"label": "1U order gateway", "height": 1, "watts": 450, "serial": "SVR-6P90M"},
    "std-2u": {"label": "2U capture server", "height": 2, "watts": 750, "serial": "SVR-8R12N"},
    "gpu-4u": {"label": "4U GPU node", "height": 4, "watts": 2400, "serial": "SVR-2G44P"},
}

# minutes to first response and whether the job had to be redone
TICKETS = {
    "Bluewire Hands": [(12, False), (18, False), (25, False), (9, False), (41, True), (14, False), (22, False), (16, False), (55, False), (11, False), (19, False), (27, True)],
    "Northgate Onsite": [(8, False), (13, False), (10, False), (15, False), (12, True), (29, False), (7, False), (11, False), (9, False), (14, False), (16, False), (10, False)],
}
