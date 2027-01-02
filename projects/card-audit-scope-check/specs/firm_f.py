# Made-up firm "f": a theatre and concert box office. 16 systems, answers written by hand.

DENY = (4096, "DenyTheRest", "Deny", "Inbound", "VirtualNetwork", "*", "*")


def allow(priority, name, source, destination, port):
    return (priority, name, "Allow", "Inbound", source, destination, port)


def net(vnet, prefix, *rules, **extra):
    return dict(vnet=vnet, prefix=prefix, rules=[*rules, DENY], **extra)


SPEC = {
    "id": "f",
    "drawing": ["ticket-api", "seat-db"],
    "vnets": {
        "vnet-house": {"space": "10.50.0.0/16", "peers": ["vnet-vendor"]},
        "vnet-vendor": {"space": "10.60.0.0/16", "peers": ["vnet-house"]},
    },
    "subnets": {
        "snet-sales": net(
            "vnet-house", "10.50.1.0/24",
            allow(100, "AllowWithinSales", "subnet:snet-sales", "subnet:snet-sales", "*"),
            allow(110, "AllowBoxOfficeToTickets", "system:boxoffice-app", "system:ticket-api", 443),
            allow(120, "AllowSupportDesktop", "system:support-jump", "subnet:snet-sales", 3389),
        ),
        "snet-foyerapp": net("vnet-house", "10.50.2.0/24", allow(100, "AllowFoyer", "subnet:snet-foyer", "system:boxoffice-app", 443)),
        "snet-member": net("vnet-house", "10.50.3.0/24", allow(100, "AllowBoxOfficeToMembers", "system:boxoffice-app", "system:member-db", 1433)),
        "snet-foyer": net("vnet-house", "10.50.4.0/24"),
        "snet-finance": net("vnet-house", "10.50.5.0/24", allow(100, "AllowOfficeShares", "subnet:snet-accounts,subnet:snet-marketing", "system:finance-share", 445)),
        "snet-accounts": net("vnet-house", "10.50.6.0/24"),
        "snet-marketing": net("vnet-house", "10.50.7.0/24"),
        "snet-jump": net(
            "vnet-house", "10.50.8.0/24",
            allow(100, "AllowVendorDesktop", "subnet:snet-vendor", "system:support-jump", 3389),
            allow(110, "AllowRotaPage", "system:rota-server", "system:support-jump", 443),
        ),
        "snet-staff": net("vnet-house", "10.50.9.0/24"),
        "snet-watch": net("vnet-house", "10.50.10.0/24", allow(100, "AllowHealthPings", "VirtualNetwork", "system:health-watch", 443)),
        "snet-vendor": net("vnet-vendor", "10.60.1.0/24"),
    },
    "nics": {"finance-share": [allow(100, "AllowAccountsOnly", "system:accounts-pcs", "system:finance-share", 445), DENY]},
    "systems": [
        ("ticket-api", "Ticket sales service", "rg-sales", "snet-sales", 4),
        ("seat-db", "Seat and order database", "rg-sales", "snet-sales", 5),
        ("kiosk-manager", "Foyer kiosk manager", "rg-sales", "snet-sales", 6),
        ("boxoffice-app", "Box office app", "rg-house", "snet-foyerapp", 4),
        ("member-db", "Friends scheme member database", "rg-members", "snet-member", 4),
        ("boxoffice-pcs", "Box office window computers", "rg-house", "snet-foyer", 4),
        ("usher-tablets", "Ushers' tablets", "rg-house", "snet-foyer", 5),
        ("finance-share", "Finance file share", "rg-office", "snet-finance", 4),
        ("accounts-pcs", "Accounts office computers", "rg-office", "snet-accounts", 4),
        ("marketing-box", "Mailing list server", "rg-office", "snet-marketing", 4),
        ("support-jump", "Vendor support jump server", "rg-support", "snet-jump", 4),
        ("vendor-desk", "Ticketing vendor's support desktop", "rg-support", "snet-vendor", 4),
        ("rota-server", "Volunteer rota server", "rg-office", "snet-staff", 4),
        ("health-watch", "Uptime monitor", "rg-support", "snet-watch", 4),
        ("build-runner", "Website build runner", "rg-build", None, 0),
        ("release-service", "Sales release pipelines", "rg-build", None, 0),
    ],
    "external": [{"name": "Card processor", "addressPrefix": "203.0.113.0/24"}],
    "flows": [
        ("boxoffice-pcs", "boxoffice-app", 443, "C", 190),
        ("boxoffice-app", "ticket-api", 443, "E", 150),
        ("boxoffice-app", "member-db", 1433, "E", 90),
        ("ticket-api", "seat-db", 1433, "C", 210),
        ("ticket-api", "203.0.113.55", 443, "E", 100),
        ("accounts-pcs", "finance-share", 445, "E", 35),
        ("marketing-box", "finance-share", 445, "D", 22),
        ("support-jump", "seat-db", 3389, "E", 7),
        ("rota-server", "support-jump", 443, "E", 25),
        ("seat-db", "health-watch", 443, "C", 45),
        ("marketing-box", "health-watch", 443, "C", 45),
        ("rota-server", "health-watch", 443, "C", 45),
        ("marketing-box", "member-db", 1433, "D", 16),
    ],
    "roles": [
        ("sp-site-build", "Contributor", "rg-sales"),
        ("sp-sales-release", "Owner", "rg-sales"),
    ],
    "connections": [
        {"name": "site-build", "system": "build-runner", "principal": "sp-site-build", "pipelines": []},
        {"name": "sales-release", "system": "release-service", "principal": "sp-sales-release", "all": True},
    ],
    "stores": [
        {"system": "member-db", "name": "member account notes", "kind": "live", "shownBy": "boxoffice-app"},
        {"system": "finance-share", "name": "renewal spreadsheet saved from the member notes", "kind": "copy", "copyOf": "member-db"},
        {"system": "marketing-box", "name": "mailing list comments", "kind": "live"},
        {"system": "rota-server", "name": "shift swap messages", "kind": "live"},
    ],
    "texts": [
        {"store": "member-db", "typedOn": "boxoffice-pcs", "text": "Renewal by phone, {spaced:f-one} 07/29, send new card pack"},
        {"store": "member-db", "typedOn": "boxoffice-pcs", "text": "Two stalls for Friday, paid {card:f-two}"},
        {"store": "member-db", "typedOn": "boxoffice-pcs", "text": "Refund went back to card **** **** **** {last4:f-two}"},
        {"store": "finance-share", "text": "renewals,Dec,{dashed:f-one},35.00,ok"},
        {"store": "marketing-box", "text": "Bounce ref 6208841900355276, address no longer valid"},
        {"store": "rota-server", "text": "Till practice used 5555 5555 5555 4444, I can cover Sunday"},
    ],
    "answers": {
        "ticket-api": (1, "On the engineers' drawing."),
        "seat-db": (1, "On the engineers' drawing."),
        "kiosk-manager": (1, "Same subnet as the drawn sales systems, although no traffic is logged."),
        "boxoffice-app": (1, "Shows the member notes, which hold card numbers."),
        "member-db": (1, "Its notes hold card numbers."),
        "boxoffice-pcs": (1, "Card numbers are typed on them."),
        "usher-tablets": (1, "Same subnet as the box office computers."),
        "finance-share": (1, "The saved spreadsheet holds a card number."),
        "accounts-pcs": (2, "Open the finance share, allowed by both the subnet and the network card."),
        "support-jump": (2, "Opens remote sessions into the seat database."),
        "vendor-desk": (2, "A rule lets it open a remote session to the jump server, although no line shows it."),
        "health-watch": (2, "A card system opens connections to it."),
        "release-service": (2, "All its pipelines may use a connection that owns the sales resource group."),
        "marketing-box": (3, "The network-card rule denies what the subnet rule allows; only a reference number."),
        "rota-server": (3, "Opens a web page on the jump server, no remote session; only a test card."),
        "build-runner": (3, "No pipeline is authorised to use its connection."),
    },
}
