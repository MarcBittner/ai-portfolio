# Made-up firm "e": a veterinary practice. 16 systems, answers written by hand.

DENY = (4096, "DenyTheRest", "Deny", "Inbound", "VirtualNetwork", "*", "*")


def allow(priority, name, source, destination, port):
    return (priority, name, "Allow", "Inbound", source, destination, port)


def net(prefix, *rules, **extra):
    return dict(vnet="vnet-clinic", prefix=prefix, rules=[*rules, DENY], **extra)


SPEC = {
    "id": "e",
    "drawing": ["terminal-hub", "plan-biller"],
    "vnets": {"vnet-clinic": {"space": "10.40.0.0/16", "dns": ["10.40.9.4"]}},
    "subnets": {
        "snet-payhub": net("10.40.1.0/24", allow(100, "AllowReceptionToHub", "subnet:snet-reception", "system:terminal-hub", 443), route_to="edge-fw"),
        "snet-billing": net("10.40.2.0/24", allow(100, "AllowAppToBiller", "system:practice-app", "system:plan-biller", 443), route_to="edge-fw"),
        "snet-records": net(
            "10.40.3.0/24",
            allow(100, "AllowAppToRecords", "system:practice-app", "system:clinic-db", 1433),
            (210, "DenyOwnerPortal", "Deny", "Inbound", "system:pet-portal", "*", "*"),
            allow(220, "AllowWebRange", "subnet:snet-web", "system:clinic-db", 1433),
        ),
        "snet-apps": net("10.40.4.0/24", allow(100, "AllowReceptionToApp", "subnet:snet-reception", "system:practice-app", 443)),
        "snet-reception": net("10.40.5.0/24"),
        "snet-retired": net("10.40.6.0/24"),
        "AzureFirewallSubnet": {"vnet": "vnet-clinic", "prefix": "10.40.7.0/26", "rules": None},
        "snet-imaging": {"vnet": "vnet-clinic", "prefix": "10.40.8.0/24", "rules": None},
        "snet-core": net("10.40.9.0/24", allow(100, "AllowLookups", "VirtualNetwork", "system:dns-box", 53)),
        "snet-web": net("10.40.10.0/24", allow(100, "AllowOwners", "Internet", "system:pet-portal", 443)),
        "snet-msg": net("10.40.11.0/24"),
    },
    "systems": [
        ("terminal-hub", "Card terminal hub", "rg-takings", "snet-payhub", 4),
        ("old-till", "Former till server", "rg-takings", "snet-payhub", 20, {"power": "deallocated", "since": "2026-08-15"}),
        ("plan-biller", "Monthly pet plan billing", "rg-takings", "snet-billing", 4),
        ("clinic-db", "Patient and owner records", "rg-records", "snet-records", 4),
        ("lab-link", "Lab result receiver", "rg-records", "snet-records", 5),
        ("practice-app", "Practice management app", "rg-records", "snet-apps", 4),
        ("reception-pcs", "Reception computers", "rg-frontdesk", "snet-reception", 4),
        ("record-vault", "Records backup vault", "rg-shared", None, 0),
        ("retired-exporter", "Retired statement exporter", "rg-attic", "snet-retired", 4, {"power": "deallocated", "since": "2026-09-30"}),
        ("dns-box", "Clinic name server", "rg-shared", "snet-core", 4),
        ("edge-fw", "Edge firewall", "rg-shared", "AzureFirewallSubnet", 4),
        ("id-service", "Staff sign-in service", "rg-shared", None, 0),
        ("patch-runner", "Patch runner", "rg-shared", None, 0, {"identity": True}),
        ("xray-archive", "X-ray image archive", "rg-imaging", "snet-imaging", 4),
        ("pet-portal", "Pet owner booking portal", "rg-portal", "snet-web", 4),
        ("reminder-sms", "Vaccination reminder sender", "rg-msg", "snet-msg", 4, {"identity": True}),
    ],
    "external": [
        {"name": "Card processor", "addressPrefix": "203.0.113.0/24"},
        {"name": "Text message service", "addressPrefix": "198.51.100.0/24"},
    ],
    "flows": [
        ("reception-pcs", "practice-app", 443, "C", 180),
        ("reception-pcs", "terminal-hub", 443, "E", 60),
        ("terminal-hub", "203.0.113.25", 443, "E", 80),
        ("practice-app", "clinic-db", 1433, "C", 200),
        ("practice-app", "plan-biller", 443, "E", 20),
        ("clinic-db", "dns-box", 53, "E", 30),
        ("practice-app", "dns-box", 53, "E", 30),
        ("pet-portal", "dns-box", 53, "E", 20),
        ("pet-portal", "clinic-db", 1433, "D", 27),
        ("reminder-sms", "198.51.100.7", 443, "E", 30),
        ("reminder-sms", "clinic-db", 1433, "D", 12),
    ],
    "signin": {"id-service": ["practice-app", "clinic-db"]},
    "backups": [{"vault": "record-vault", "protectedItem": "clinic-db", "retentionDays": 30, "lastRecoveryPoint": "2027-01-03"}],
    "groups": {"grp-patching": ["mi-patch-runner"]},
    "roles": [
        ("grp-patching", "Virtual Machine Contributor", "subscription"),
        ("mi-reminder-sms", "Contributor", "rg-msg"),
    ],
    "stores": [
        {"system": "clinic-db", "name": "visit and account notes", "kind": "live", "shownBy": "practice-app"},
        {"system": "retired-exporter", "name": "statement files left on disk", "kind": "copy", "copyOf": "clinic-db"},
        {"system": "xray-archive", "name": "image study comments", "kind": "live"},
        {"system": "pet-portal", "name": "appointment request messages", "kind": "live"},
    ],
    "texts": [
        {"store": "clinic-db", "typedOn": "reception-pcs", "text": "Owner paying Biscuit's dental by phone: {dashed:e-one}, 02/29"},
        {"store": "clinic-db", "typedOn": "reception-pcs", "text": "Insurance excess taken. Visa read over counter {split:e-two}"},
        {"store": "clinic-db", "typedOn": "reception-pcs", "text": "Microchip 900182000456123, weight 31.4 kg"},
        {"store": "retired-exporter", "text": "statement;2026-09;balance 212.50;paid by {card:e-three}"},
        {"store": "xray-archive", "text": "Sensor plate serial 1002388477192038 recalibrated"},
        {"store": "pet-portal", "text": "I paid last time with the card ending {last4:e-one}, can you use it again?"},
    ],
    "answers": {
        "terminal-hub": (1, "On the engineers' drawing."),
        "plan-biller": (1, "On the engineers' drawing."),
        "clinic-db": (1, "Its account notes hold card numbers."),
        "lab-link": (1, "Same subnet as the records database, although no traffic is logged."),
        "practice-app": (1, "Shows the notes that hold card numbers."),
        "reception-pcs": (1, "Card numbers are typed on them."),
        "record-vault": (1, "Backs up the records database, which holds card numbers."),
        "retired-exporter": (1, "Switched off, but its files still hold a card number."),
        "dns-box": (2, "Name server of the clinic network."),
        "edge-fw": (2, "Traffic from the payment subnets is routed through it."),
        "id-service": (2, "Card systems depend on it for sign-in."),
        "patch-runner": (2, "Its group may change virtual machines across the subscription."),
        "xray-archive": (2, "Its subnet has no rules, so card systems can open connections to it."),
        "old-till": (3, "Switched off and holds no number, so the shared subnet does not bring it in."),
        "pet-portal": (3, "A better-numbered rule denies what a later rule would allow; only a masked number."),
        "reminder-sms": (3, "Only denied lines to the records; its rights cover its own resource group."),
    },
}
