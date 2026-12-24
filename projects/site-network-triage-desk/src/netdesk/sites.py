"""Invented network: three warehouses and one remote office, as they stand on the morning the tickets arrive."""

VLANS = {10: "Staff", 30: "Scanners", 40: "Printers", 60: "Cameras", 90: "Guest", 99: "Management"}


def _site(name, kind, gear, octet):
    nets = {v: f"10.{octet}.{v}.0/24" for v in VLANS}
    return {
        "name": name,
        "kind": kind,
        "gear": gear,
        "nets": nets,
        "ssids": {"Warehouse-Scan": 30, "Staff": 10, "Guest": 90},
        "uplink_vlans": list(VLANS),
        "access_ports": {"label-printer": 40, "packing-pc": 10, "camera-nvr": 60},
        "dhcp": {v: {"size": 200, "used": 60, "lease_hours": 24, "dns": "10.1.0.53"} for v in VLANS},
        "tunnel": {"up": True, "selectors": sorted(nets[v] for v in (10, 30, 40, 99))},
        "firmware": "current",
        "management": {"telnet": False, "snmp_community": "site-ro-7f", "wan_admin": False},
        "policies": [
            {"id": 10, "name": "staff-to-apps", "src": [10], "dst": "hq-apps", "ports": [443], "action": "accept"},
            {"id": 20, "name": "scanners-to-wms", "src": [30], "dst": "wms", "ports": [443], "action": "accept"},
            {"id": 30, "name": "printers-to-print", "src": [40], "dst": "print-server", "ports": [631], "action": "accept"},
            {"id": 80, "name": "guest-to-internet", "src": [90], "dst": "internet", "ports": [443], "action": "accept"},
            {"id": 90, "name": "guest-to-inside", "src": [90], "dst": "inside", "ports": [0], "action": "deny"},
        ],
    }


def seed():
    sites = {
        "RNO": _site("Reno fulfillment center", "warehouse", "Meraki", 20),
        "MEM": _site("Memphis fulfillment center", "warehouse", "Meraki", 30),
        "ALN": _site("Allentown warehouse", "warehouse", "UniFi", 40),
        "OMA": _site("Omaha remote office", "office", "UniFi", 50),
    }
    sites["RNO"]["uplink_vlans"] = [10, 40, 60, 90, 99]
    sites["RNO"]["policies"] = [p for p in sites["RNO"]["policies"] if p["id"] != 20]
    sites["MEM"]["dhcp"][30] = {"size": 60, "used": 60, "lease_hours": 192, "dns": "10.1.0.53"}
    sites["ALN"]["access_ports"]["label-printer"] = 10
    sites["ALN"]["firmware"] = "two releases behind"
    sites["ALN"]["management"] = {"telnet": True, "snmp_community": "public", "wan_admin": False}
    sites["OMA"]["tunnel"]["selectors"] = [s for s in sites["OMA"]["tunnel"]["selectors"] if s != "10.50.10.0/24"]
    sites["MEM"]["policies"].insert(0, {"id": 5, "name": "vendor-temp", "src": [90], "dst": "inside", "ports": [0], "action": "accept"})
    sites["MEM"]["tunnel"]["selectors"].append("10.30.90.0/24")
    return {
        "sites": sites,
        "dns": {"wms.corp.example": "wms", "print.corp.example": "print-server", "apps.corp.example": "hq-apps"},
        "users": {
            "jordan.lee": {"enabled": True, "groups": ["staff"], "mfa": True, "role": "new hire, inventory control"},
            "sam.ortiz": {"enabled": True, "groups": ["staff", "remote-access"], "mfa": True, "role": "site lead"},
        },
    }


TICKETS = [
    {"id": "INC-2041", "site": "RNO", "priority": "P1", "title": "Dock scanners cannot reach the warehouse system",
     "report": "Since the switch swap last night no handheld scanner on the dock can confirm a pick. Laptops are fine.",
     "who": "Dock supervisor", "client": "ssid:Warehouse-Scan", "dest": "wms.corp.example", "port": 443},
    {"id": "INC-2042", "site": "MEM", "priority": "P1", "title": "Some scanners get no address at shift change",
     "report": "About a third of the scanners show no network when second shift picks them up.",
     "who": "Shift manager", "client": "ssid:Warehouse-Scan", "dest": "wms.corp.example", "port": 443},
    {"id": "INC-2043", "site": "ALN", "priority": "P2", "title": "Label printer at packing stopped printing",
     "report": "The printer was moved to a new wall jack this morning. Labels queue and never come out.",
     "who": "Packing lead", "client": "port:label-printer", "dest": "print.corp.example", "port": 631},
    {"id": "INC-2044", "site": "OMA", "priority": "P2", "title": "Omaha staff cannot open the internal apps",
     "report": "The internet works. Internal apps time out for everyone on the Staff network.",
     "who": "Office manager", "client": "ssid:Staff", "dest": "apps.corp.example", "port": 443},
    {"id": "REQ-318", "site": "RNO", "priority": "P3", "title": "New hire cannot connect to the VPN",
     "report": "Jordan started on Monday and is refused by the VPN client at home.",
     "who": "People team", "client": "vpn:jordan.lee", "dest": "apps.corp.example", "port": 443},
]
