"""Three synthetic customers: call notes, floor inventory and the recorded environment (existing subnets, RADIUS)."""

from __future__ import annotations


def floor(fid, name, sqft, env, staff, wired=None, wifi_extra=0):
    base = {"phone": 0, "printer": 0, "desktop": 0, "camera": 0, "iot": 0}
    return {"id": fid, "name": name, "sqft": sqft, "env": env, "staff": staff, "wired": {**base, **(wired or {})}, "wifi_extra": wifi_extra}


CUSTOMERS = {
    "cedar-point": {
        "id": "cedar-point", "name": "Cedar Point Advisory", "vertical": "Professional services, one headquarters",
        "notes": [
            "IT director: 180 people over three floors, and the access switches are eight years old. Two stacks failed last year.",
            "IT director: Wi-Fi drops on the open-plan second floor whenever the whole sales team is in on Tuesdays.",
            "Security lead: auditors want 802.1X on every wired port and on Wi-Fi by Q3. We have no RADIUS today.",
            "Security lead: about 60 desk phones and 14 printers. The printers cannot do 802.1X.",
            "Office manager: visitors use one shared Wi-Fi password. Guests need an isolated internet-only network.",
            "IT director: I log into four tools to see one client. I want one dashboard.",
            "CFO: the budget is approved if install is done before the lease-end move on March 31.",
            "CFO: can the network be bought as a subscription with one bill?",
            "IT director: we would love Wi-Fi 7 in the six conference rooms, if it is real.",
        ],
        "sites": [{"id": "hq", "name": "Headquarters", "floors": [
            floor("hq-1", "Floor 1 lobby and conference rooms", 14000, "office", 40, {"phone": 18, "printer": 4, "camera": 6, "iot": 6}),
            floor("hq-2", "Floor 2 open-plan sales", 16000, "open", 90, {"phone": 24, "printer": 5, "desktop": 20, "iot": 4}),
            floor("hq-3", "Floor 3 engineering and finance", 15000, "office", 50, {"phone": 18, "printer": 5, "desktop": 12, "iot": 4})]}],
        "legacy": [], "radius": [],
    },
    "mesa-verde": {
        "id": "mesa-verde", "name": "Mesa Verde Distribution", "vertical": "Warehouse and logistics, one site",
        "notes": [
            "Operations manager: 90,000 square feet of racking at 30 feet, plus an 8,000 square foot office. About 100 people.",
            "Operations manager: pickers roam with 40 handheld scanners. Scans fail when they cross the east dock.",
            "Operations manager: 36 PoE cameras today on a separate switch that nobody patches.",
            "Operations manager: a 15,000 square foot cold zone at -20 C. Our current switch there has died twice.",
            "IT manager: two internet circuits from different carriers, and a failover has never been tested.",
            "IT manager: 14 label printers and a few kiosks, all wired.",
            "IT manager: I want guests, meaning drivers, kept off the warehouse network.",
            "Operations manager: peak season starts in October. Nothing can change after September 15.",
        ],
        "sites": [{"id": "dc", "name": "Distribution centre", "floors": [
            floor("dc-w", "Warehouse floor", 75000, "warehouse", 60, {"printer": 10, "camera": 30, "iot": 8}, wifi_extra=40),
            floor("dc-c", "Cold zone", 15000, "warehouse", 8, {"printer": 2, "camera": 6, "iot": 4}, wifi_extra=6),
            floor("dc-o", "Office", 8000, "office", 32, {"phone": 24, "printer": 2, "desktop": 14, "iot": 2})]}],
        "legacy": [], "radius": [],
    },
    "bluff-street": {
        "id": "bluff-street", "name": "Bluff Street Clinics", "vertical": "Healthcare clinics, two sites",
        "notes": [
            "IT lead: two clinics, Lakeshore and Riverside, 120 staff in total. Both grew from the same template, so they share the 10.20 address range.",
            "IT lead: Lakeshore imaging devices are vendor-locked to 10.20.0.0/16. We cannot renumber Lakeshore.",
            "Compliance officer: an audit is coming. Every wired port needs 802.1X, with a fallback for imaging devices and printers that cannot do it.",
            "Compliance officer: we run two RADIUS servers already, in the Lakeshore server room.",
            "IT lead: the electronic records system must reach both clinics on the same patient network.",
            "IT lead: we want one bill and the ability to see an outage before the front desk calls us.",
            "Clinic manager: Riverside Wi-Fi is unusable in the exam rooms because of the shielding.",
            "IT lead: guests and patients need an isolated network at both sites.",
        ],
        "sites": [
            {"id": "lake", "name": "Lakeshore clinic", "floors": [
                floor("lake-1", "Lakeshore ground floor", 12000, "clinic", 45, {"phone": 20, "printer": 6, "desktop": 14, "iot": 12}),
                floor("lake-2", "Lakeshore imaging", 6000, "clinic", 15, {"phone": 6, "printer": 2, "desktop": 6, "iot": 14})]},
            {"id": "river", "name": "Riverside clinic", "floors": [
                floor("river-1", "Riverside clinic floor", 10000, "clinic", 60, {"phone": 24, "printer": 6, "desktop": 18, "iot": 10})]},
        ],
        "legacy": [
            {"site": "lake", "segment": "staff", "vlan": 10, "subnet": "10.20.0.0/16", "locked": True},
            {"site": "river", "segment": "staff", "vlan": 10, "subnet": "10.20.4.0/22", "locked": False},
        ],
        "radius": [{"name": "rad-lake-1", "ip": "10.20.9.5"}, {"name": "rad-lake-2", "ip": "10.20.9.6"}],
    },
}

GUIDED = ["cedar-point", "bluff-street", "mesa-verde"]
