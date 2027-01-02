# Made-up firm "d": bicycle and scooter hire. 16 systems, answers written by hand.

DENY = (4096, "DenyTheRest", "Deny", "Inbound", "VirtualNetwork", "*", "*")


def allow(priority, name, source, destination, port):
    return (priority, name, "Allow", "Inbound", source, destination, port)


def net(vnet, prefix, *rules, **extra):
    return dict(vnet=vnet, prefix=prefix, rules=[*rules, DENY], **extra)


SPEC = {
    "id": "d",
    "drawing": ["kiosk-gateway", "fare-ledger"],
    "vnets": {
        "vnet-hire": {"space": "10.20.0.0/16", "peers": ["vnet-depot"]},
        "vnet-depot": {"space": "10.30.0.0/16", "peers": ["vnet-hire"]},
    },
    "subnets": {
        "snet-fares": net(
            "vnet-hire", "10.20.1.0/24",
            allow(100, "AllowWithinFares", "subnet:snet-fares", "subnet:snet-fares", "*"),
            allow(110, "AllowCounterToKiosk", "system:counter-app", "system:kiosk-gateway", 443),
            allow(120, "AllowShellFromBastion", "system:bastion", "subnet:snet-fares", 22),
        ),
        "snet-counter": net("vnet-hire", "10.20.2.0/24", allow(100, "AllowDeskToApp", "subnet:snet-desk", "system:counter-app", 443)),
        "snet-bookdata": net(
            "vnet-hire", "10.20.3.0/24",
            allow(100, "AllowAppToBookings", "system:counter-app", "system:booking-db", 5432),
            allow(110, "AllowWorkshopLookup", "system:depot-tool", "system:booking-db", 5432),
        ),
        "snet-desk": net("vnet-hire", "10.20.4.0/24"),
        "snet-sandbox": net("vnet-hire", "10.20.5.0/24"),
        "snet-admin": net("vnet-hire", "10.20.8.0/24", allow(100, "AllowOpsShell", "subnet:snet-opsusers", "system:bastion", 22)),
        "snet-telemetry": net("vnet-hire", "10.20.10.0/24"),
        "snet-map": net("vnet-hire", "10.20.11.0/24", allow(100, "AllowPublicMap", "Internet", "system:dock-map", 443)),
        "snet-web": net("vnet-hire", "10.20.20.0/24", allow(100, "AllowPublicSite", "Internet", "system:promo-site", 443)),
        "snet-opsusers": net("vnet-depot", "10.30.1.0/24"),
        "snet-workshop": net("vnet-depot", "10.30.2.0/24"),
        "snet-metrics": net("vnet-depot", "10.30.3.0/24", allow(100, "AllowMetricsPush", "VirtualNetwork", "system:metrics-box", 443)),
    },
    "systems": [
        ("kiosk-gateway", "Dock kiosk card gateway", "rg-fares", "snet-fares", 4),
        ("fare-ledger", "Fare payment ledger", "rg-fares", "snet-fares", 5),
        ("receipt-mailer", "Receipt mailer", "rg-fares", "snet-fares", 6),
        ("counter-app", "Hire counter app", "rg-counter", "snet-counter", 4),
        ("booking-db", "Hire agreement database", "rg-bookings", "snet-bookdata", 4),
        ("counter-pcs", "Hire counter computers", "rg-counter", "snet-desk", 4),
        ("sandbox-db", "Developers' sandbox database", "rg-sandbox", "snet-sandbox", 4),
        ("dock-map", "Dock availability map", "rg-public", "snet-map", 4),
        ("ride-telemetry", "Ride telemetry collector", "rg-fleet", "snet-telemetry", 4, {"identity": True}),
        ("depot-tool", "Workshop repair tool", "rg-fleet", "snet-workshop", 4),
        ("bastion", "Shell jump host", "rg-ops", "snet-admin", 4),
        ("ops-laptops", "Operations laptops", "rg-ops", "snet-opsusers", 4),
        ("release-pipeline", "Release pipelines", "rg-ops", None, 0),
        ("log-hub", "Log workspace", "rg-ops", None, 0),
        ("metrics-box", "Metrics server", "rg-ops", "snet-metrics", 4),
        ("promo-site", "Promotions website", "rg-public", "snet-web", 4, {"identity": True}),
    ],
    "external": [{"name": "Card processor", "addressPrefix": "203.0.113.0/24"}],
    "flows": [
        ("counter-pcs", "counter-app", 443, "C", 140),
        ("counter-app", "booking-db", 5432, "E", 160),
        ("counter-app", "kiosk-gateway", 443, "E", 70),
        ("kiosk-gateway", "fare-ledger", 5432, "C", 120),
        ("kiosk-gateway", "203.0.113.40", 443, "E", 90),
        ("ops-laptops", "bastion", 22, "E", 25),
        ("bastion", "fare-ledger", 22, "E", 8),
        ("fare-ledger", "metrics-box", 443, "C", 40),
        ("booking-db", "metrics-box", 443, "C", 30),
        ("ride-telemetry", "metrics-box", 443, "C", 50),
        ("promo-site", "metrics-box", 443, "C", 30),
        ("dock-map", "metrics-box", 443, "C", 30),
        ("ride-telemetry", "fare-ledger", 5432, "D", 18),
        ("promo-site", "booking-db", 5432, "D", 9),
    ],
    "diagnostics": {"log-hub": ["kiosk-gateway", "fare-ledger"]},
    "roles": [
        ("sp-release-fares", "Contributor", "rg-fares"),
        ("mi-promo-site", "Contributor", "rg-fares", {"endDateTime": "2026-12-30"}),
        ("mi-ride-telemetry", "Reader", "subscription"),
    ],
    "connections": [{"name": "fares-release", "system": "release-pipeline", "principal": "sp-release-fares", "pipelines": ["ship-kiosk-gateway"]}],
    "stores": [
        {"system": "booking-db", "name": "hire agreement notes", "kind": "live", "shownBy": "counter-app"},
        {"system": "sandbox-db", "name": "hire notes restored for trying out a change", "kind": "copy", "copyOf": "booking-db"},
        {"system": "dock-map", "name": "dock hardware register", "kind": "live"},
        {"system": "promo-site", "name": "competition entry comments", "kind": "live"},
    ],
    "texts": [
        {"store": "booking-db", "typedOn": "counter-pcs", "text": "Tourist pair, 2 e-bikes 3 days. Deposit on {spaced:d-one} exp 09/28"},
        {"store": "booking-db", "typedOn": "counter-pcs", "text": "Chip reader was down so keyed it: {card:d-two}"},
        {"store": "booking-db", "typedOn": "counter-pcs", "text": "Damage fee 45.00 charged to card ending {last4:d-one}"},
        {"store": "sandbox-db", "text": "Chip reader was down so keyed it: {card:d-two}"},
        {"store": "dock-map", "text": "Dock 14 lock unit serial 8804127753109646, replaced in May"},
        {"store": "dock-map", "text": "Battery cabinet asset no 7300192844551207"},
        {"store": "promo-site", "text": "my friend says the test card 4111 1111 1111 1111 is funny, pick me"},
    ],
    "answers": {
        "kiosk-gateway": (1, "On the engineers' drawing."),
        "fare-ledger": (1, "On the engineers' drawing."),
        "receipt-mailer": (1, "Same subnet as the drawn payment systems, although no traffic is logged."),
        "counter-app": (1, "Shows the hire notes, which hold card numbers."),
        "booking-db": (1, "Its notes hold card numbers."),
        "counter-pcs": (1, "Card numbers are typed on them."),
        "sandbox-db": (1, "Its restored copy holds a card number."),
        "depot-tool": (2, "A rule lets it open the hire database, although no line shows it."),
        "bastion": (2, "Opens shell sessions into the fare ledger."),
        "ops-laptops": (2, "Open shell sessions to the jump host, which passes access on."),
        "release-pipeline": (2, "Its authorised pipeline can write to the fares resource group."),
        "log-hub": (2, "Keeps the logs of card systems."),
        "metrics-box": (2, "Card systems open connections to it."),
        "dock-map": (3, "Only a serial and an asset number; talks to metrics, which passes nothing on."),
        "ride-telemetry": (3, "Only denied lines toward card systems; may only read."),
        "promo-site": (3, "Its write right ended on December 30, its line to the database is denied, and it holds only a test card."),
    },
}
