"""Three invented sites. Access point models and their figures are planning assumptions, not any vendor's data sheet."""

AP_MODELS = {
    "wifi6": {"name": "Wi-Fi 6 access point", "poe_w": 30, "needs": "802.3at", "port_gbps": 2.5, "six_ghz": False, "widths": (20, 40, 80)},
    "wifi6e": {"name": "Wi-Fi 6E access point", "poe_w": 30, "needs": "802.3at", "port_gbps": 2.5, "six_ghz": True, "widths": (40, 80, 160)},
    "wifi7": {"name": "Wi-Fi 7 access point", "poe_w": 45, "needs": "802.3bt", "port_gbps": 10.0, "six_ghz": True, "widths": (80, 160, 320)},
}
# Usable downstream Mb/s of one access point in the upgrade band, by channel width, for planning only.
AP_MBPS = {"wifi6": {20: 180, 40: 350, 80: 650}, "wifi6e": {40: 450, 80: 850, 160: 1500}, "wifi7": {80: 1100, 160: 2000, 320: 3200}}
# Non-overlapping channels in the United States band plan (5 GHz includes DFS channels).
CHANNELS = {"5 GHz": {20: 25, 40: 12, 80: 6, 160: 2}, "6 GHz": {20: 59, 40: 29, 80: 14, 160: 7, 320: 3}}
COVERAGE_SQFT = {"open": 3000, "drywall": 2000, "brick": 1200, "racking": 4000}
ACTIVE_PER_AP = 40
POE_WATTS = {"802.3af": 15, "802.3at": 30, "802.3bt": 60}
UPGRADE_SWITCH = {"name": "48-port multigigabit 802.3bt switch", "poe": "802.3bt", "budget_w": 1440, "port_gbps": 10.0, "uplink_gbps": 50.0, "ports": 48}


def _area(name, sqft, walls, devices, active, mbps, six, closet):
    return {"name": name, "sqft": sqft, "walls": walls, "devices": devices, "active": active, "mbps": mbps, "six_ghz_share": six, "closet": closet}


def _switch(name, closet, ports, used, poe, budget, load, port_gbps, uplink):
    return {"name": name, "closet": closet, "ports": ports, "used": used, "poe": poe, "budget_w": budget, "load_w": load, "port_gbps": port_gbps, "uplink_gbps": uplink}


def _role(key, label, vlan, devices, auth, dscp, reaches):
    return {"key": key, "label": label, "vlan": vlan, "devices": devices, "auth": auth, "dscp": dscp, "reaches": reaches}


RESOURCES = {"internet": "Internet", "apps": "Business applications", "files": "File and print servers",
             "voice": "Call control", "video": "Camera recorder", "admin": "Network management"}

SITES = {
    "school": {
        "name": "Ridgeline High School", "kind": "Public high school, one building",
        "ask": "Every classroom runs testing on laptops at once. The board approved Wi-Fi 7 and wants to keep the current switches.",
        "areas": [_area("Classroom wing A", 22000, "brick", 620, 0.7, 4, 0.25, "IDF-A"), _area("Classroom wing B", 18000, "brick", 480, 0.7, 4, 0.25, "IDF-B"),
                  _area("Library and commons", 11000, "open", 260, 0.6, 5, 0.4, "IDF-A"), _area("Gym and auditorium", 16000, "open", 500, 0.5, 2, 0.2, "IDF-B")],
        "switches": [_switch("sw-idf-a", "IDF-A", 48, 14, "802.3at", 740, 110, 1.0, 10.0), _switch("sw-idf-b", "IDF-B", 48, 18, "802.3at", 370, 130, 1.0, 10.0)],
        "roles": [_role("staff", "Staff", 10, 140, "WPA3-Enterprise", 0, ["internet", "apps", "files"]),
                  _role("student", "Students", 20, 1500, "WPA3-Enterprise", 0, ["internet", "apps"]),
                  _role("voice", "Phones", 30, 60, "WPA3-SAE", 46, ["voice"]),
                  _role("iot", "Printers and sensors", 40, 85, "WPA2-PSK", 0, ["files"]),
                  _role("camera", "Cameras", 50, 48, "Wired 802.1X", 34, ["video"]),
                  _role("guest", "Guests", 99, 100, "Open with encryption (OWE)", 8, ["internet"])],
    },
    "warehouse": {
        "name": "Northgate Distribution", "kind": "Warehouse with office mezzanine",
        "ask": "Handheld scanners drop between aisles and the integrator quoted a full switch replacement. Which parts are really needed?",
        "areas": [_area("Racking aisles", 80000, "racking", 140, 0.8, 1, 0.0, "MDF"), _area("Loading dock", 20000, "open", 45, 0.8, 2, 0.1, "MDF"),
                  _area("Office mezzanine", 6000, "drywall", 90, 0.6, 6, 0.6, "IDF-M")],
        "switches": [_switch("sw-mdf", "MDF", 48, 6, "802.3bt", 1440, 160, 2.5, 25.0), _switch("sw-mezz", "IDF-M", 24, 10, "802.3af", 190, 60, 1.0, 1.0)],
        "roles": [_role("staff", "Office staff", 10, 70, "WPA3-Enterprise", 0, ["internet", "apps", "files"]),
                  _role("scanner", "Scanners", 20, 120, "WPA2-Enterprise", 26, ["apps"]),
                  _role("voice", "Phones", 30, 25, "WPA3-SAE", 46, ["voice"]),
                  _role("iot", "Conveyor controllers", 40, 30, "WPA2-PSK", 0, ["apps"]),
                  _role("camera", "Cameras", 50, 64, "Wired 802.1X", 34, ["video"]),
                  _role("guest", "Drivers and visitors", 99, 20, "Open with encryption (OWE)", 8, ["internet"])],
    },
    "clinic": {
        "name": "Lakeview Clinics", "kind": "Outpatient clinic, first of six sites",
        "ask": "A provider manages the network for six clinics and wants one template they can push from the cloud without a truck roll.",
        "areas": [_area("Exam rooms", 7000, "drywall", 85, 0.6, 5, 0.5, "IDF-1"), _area("Waiting and front desk", 3000, "open", 70, 0.5, 3, 0.35, "IDF-1"),
                  _area("Imaging suite", 2500, "brick", 20, 0.7, 40, 0.5, "IDF-1")],
        "switches": [_switch("sw-clinic", "IDF-1", 48, 22, "802.3at", 740, 160, 2.5, 10.0)],
        "roles": [_role("staff", "Clinical staff", 10, 65, "WPA3-Enterprise", 0, ["internet", "apps", "files"]),
                  _role("device", "Medical devices", 20, 34, "WPA2-Enterprise", 18, ["apps"]),
                  _role("voice", "Phones", 30, 20, "WPA3-SAE", 46, ["voice"]),
                  _role("guest", "Patients", 99, 60, "Open with encryption (OWE)", 8, ["internet"])],
    },
}
