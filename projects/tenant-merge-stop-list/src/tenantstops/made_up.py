"""The made-up company behind the page: a campground booking firm with six Azure accounts."""

from datetime import datetime

from tenantstops.exports import GITHUB_IP, OFFICE_EGRESS, TODAY, Exports, gid

KV = "Microsoft.KeyVault/vaults"
WEB = "Microsoft.Web/sites"
ST = "Microsoft.Storage/storageAccounts"

PRIYA = "Priya Nair, Bookings team"
OMAR = "Omar Haddad, Payments team"
LENA = "Lena Vogt, Front desk team"
JONAS = "Jonas Ekberg, Reports team"
MIRA = "Mira Sousa, IT operations"
DANA = "Dana Whitfield, Finance"


def build() -> Exports:
    x = Exports("campsite")
    for key, name in (("main", "Main"), ("bookings", "Bookings"), ("payments", "Payments"),
                      ("frontdesk", "Front desk"), ("reports", "Reports"), ("stafftools", "Staff tools")):
        x.account(key, name, main=key == "main")

    x.resource("main", "log-central", "Microsoft.OperationalInsights/workspaces", "Central logs", MIRA, cost=410)
    x.resource("main", "kv-main", KV, "Main key store", MIRA, cost=12)

    # Staff tools
    x.resource("stafftools", "stshared", ST, "Shared files", MIRA, cost=95)
    x.resource("stafftools", "app-wiki", WEB, "Team wiki", MIRA, cost=70, identity="SystemAssigned", runs=True)
    x.resource("stafftools", "func-backup", WEB, "Nightly backup", MIRA, cost=25, kind="functionapp",
               identity="SystemAssigned", runs=True)
    x.resource("stafftools", "func-chat", WEB, "Staff chat helper", MIRA, cost=18, kind="functionapp", runs=True)

    # Bookings
    x.resource("bookings", "app-booking", WEB, "Booking website", PRIYA, matters="campers", cost=640,
               identity="SystemAssigned", runs=True)
    x.resource("bookings", "app-bookingapi", WEB, "Booking service", PRIYA, matters="campers", cost=580,
               identity="SystemAssigned", runs=True)
    x.resource("bookings", "psql-bookings", "Microsoft.DBforPostgreSQL/flexibleServers", "Bookings database", PRIYA,
               matters="campers", cost=910, properties={"authConfig": {"activeDirectoryAuth": "Enabled"}})
    x.resource("bookings", "func-mail", WEB, "Confirmation mailer", PRIYA, matters="campers", cost=60,
               kind="functionapp", identity="SystemAssigned", runs=True)
    x.resource("bookings", "redis-avail", "Microsoft.Cache/redis", "Free-pitch cache", PRIYA, matters="campers",
               cost=210)

    # Payments
    x.resource("payments", "app-pay", WEB, "Payment service", OMAR, matters="money", cost=720,
               identity="SystemAssigned", runs=True)
    x.resource("payments", "kv-pay", KV, "Passwords and keys", OMAR, matters="money", cost=15,
               properties={"tenantId": x.accounts["payments"]["tenantId"]})
    x.resource("payments", "func-refund", WEB, "Refund job", OMAR, matters="money", cost=40, kind="functionapp",
               identity="UserAssigned", runs=True)
    x.resource("payments", "sql-ledger", "Microsoft.Sql/servers", "Payment records", OMAR, matters="money",
               cost=830)
    x.resource("payments", "func-cards", WEB, "Card notice receiver", OMAR, matters="money", cost=55,
               kind="functionapp", identity="SystemAssigned", runs=True)

    # Front desk
    x.resource("frontdesk", "aks-desk", "Microsoft.ContainerService/managedClusters",
               "Check-in app (Kubernetes cluster)", LENA, matters="campers", cost=690,
               identity="SystemAssigned", runs=True)
    x.resource("frontdesk", "stsitemaps", ST, "Site maps", LENA, matters="campers", cost=35)
    x.resource("frontdesk", "func-gate", WEB, "Gate code sender", LENA, matters="campers", cost=30,
               kind="functionapp", runs=True)
    x.resource("frontdesk", "sql-desk", "Microsoft.Sql/servers", "Front desk database", LENA, matters="campers",
               cost=260)

    # Reports
    x.resource("reports", "kv-reports", KV, "Reports key store", JONAS, cost=9,
               properties={"tenantId": x.accounts["reports"]["tenantId"]})
    x.resource("reports", "streports", ST, "Report files", JONAS, matters="money", cost=140,
               identity="", properties={"encryption": {"keySource": "Microsoft.Keyvault", "keyvaultproperties": {
                   "keyname": "report-files", "keyvaulturi": "https://kv-reports.vault.azure.net/"}}})
    x.resource("reports", "func-night", WEB, "Nightly report job", JONAS, matters="money", cost=75,
               kind="functionapp", identity="SystemAssigned", runs=True)
    x.resource("reports", "app-dash", WEB, "Owner dashboard", JONAS, cost=120, identity="SystemAssigned",
               runs=True)
    x.resource("reports", "fab-crunch", "Microsoft.Fabric/capacities", "Number cruncher", JONAS, cost=520)

    x.office("stafftools")
    x.endpoint("stafftools", "stshared", "10.20.4.5")
    x.endpoint("bookings", "psql-bookings", "10.21.4.5")
    x.definitions.append({"name": gid("roledefinition", "Campsite Operator"), "roleName": "Campsite Operator",
                          "roleType": "CustomRole",
                          "permissions": [{"actions": ["Microsoft.Web/sites/read",
                                                       "Microsoft.Web/sites/restart/action"]}],
                          "assignableScopes": [f"/subscriptions/{x.accounts['bookings']['subscriptionId']}"]})
    x.resource("payments", "deny-public-storage", "Microsoft.Authorization/policyAssignments",
               "Rule: no public file stores", OMAR)

    night, const = "nightly", "constant"

    def ip(key: str) -> str:
        return x.res(key)["properties"]["outboundIpAddresses"]

    def mi(source: str, role: str, target: str, account: str, pattern: str, **kw) -> None:
        pid = x.res(source)["identity"]["principalId"]
        x.grant(pid, "ServicePrincipal", role, target, **kw)
        x.every(pid, pattern, account=account, ip=ip(source))

    def app(source: str, home: str, display: str, account: str, role: str, target: str, pattern: str,
            **kw) -> None:
        a = next((a for a in x.applications if a["appId"] == gid("campsite", "app", f"{home}/{display}")), None)
        a = a or x.app(f"{home}/{display}", home, display)
        pid = x.service_principal(a, account)
        x.grant(pid, "ServicePrincipal", role, target, **kw)
        x.every(pid, pattern, account=account, ip=ip(source))

    def release(repo: str, site: str, account: str) -> None:
        x.repo(repo, deploys=site)
        a = x.app(f"{account}/{repo}", account, f"release {x.res(site)['tags']['service']}",
                  federated=[f"repo:{repo}:environment:prod"])
        pid = x.service_principal(a, account)
        x.grant(pid, "ServicePrincipal", "Website Contributor", site)
        x.every(pid, "release", account=account, ip=GITHUB_IP)

    # programs that open things in their own account
    mi("func-backup", "Storage Blob Data Contributor", "stshared", "stafftools", night)
    mi("app-wiki", "Storage Blob Data Contributor", "stshared", "stafftools", const)
    mi("app-booking", "Contributor", "redis-avail", "bookings", const)
    mi("app-bookingapi", "pg_write_all_data", "psql-bookings", "bookings", const)
    mi("func-mail", "pg_read_all_data", "psql-bookings", "bookings", const)
    mi("app-pay", "Key Vault Secrets User", "kv-pay", "payments", const)
    mi("func-refund", "Key Vault Secrets User", "kv-pay", "payments", night)
    mi("func-cards", "SQL DB Contributor", "sql-ledger", "payments", const)
    mi("aks-desk", "Storage Blob Data Reader", "stsitemaps", "frontdesk", const, scope="group")
    mi("func-night", "Storage Blob Data Contributor", "streports", "reports", night)
    mi("app-dash", "Storage Blob Data Reader", "streports", "reports", const)

    # programs that open things in another account: app registrations, never managed identities
    app("func-mail", "bookings", "mail-templates", "stafftools", "Storage Blob Data Reader", "stshared", const)
    app("func-refund", "payments", "refund-export", "stafftools", "Storage Blob Data Reader", "stshared", night,
        shout=True)
    app("func-night", "reports", "report-loader", "stafftools", "Storage Blob Data Reader", "stshared", night)
    app("app-dash", "reports", "dashboard", "stafftools", "Storage Blob Data Reader", "stshared", const)
    app("app-bookingapi", "bookings", "booking-service", "payments", "Key Vault Secrets User", "kv-pay", const)
    app("app-bookingapi", "bookings", "booking-service", "payments", "SQL DB Contributor", "sql-ledger", const)
    app("func-refund", "payments", "refund-export", "bookings", "pg_read_all_data", "psql-bookings", night)
    app("aks-desk", "frontdesk", "check-in", "bookings", "pg_write_all_data", "psql-bookings", const)
    app("func-gate", "frontdesk", "gate-codes", "payments", "Key Vault Secrets User", "kv-pay", const)
    app("func-night", "reports", "report-loader", "bookings", "pg_read_all_data", "psql-bookings", night)
    app("func-night", "reports", "report-loader", "payments", "SQL DB Contributor", "sql-ledger", night)
    app("app-dash", "reports", "dashboard", "frontdesk", "Reader", "sql-desk", const)
    app("func-backup", "stafftools", "backup", "bookings", "pg_read_all_data", "psql-bookings", night)
    app("func-chat", "stafftools", "chat-helper", "frontdesk", "Reader", "sql-desk", const)

    release("campsite/booking-web", "app-booking", "bookings")
    release("campsite/booking-service", "app-bookingapi", "bookings")
    release("campsite/payment-service", "app-pay", "payments")

    # people, some through a group inside a group
    nina = x.user("main", "nina", "Nina Berg")
    theo = x.user("main", "theo", "Theo Marsh")
    sam = x.user("main", "sam", "Sam Okoro")
    ruth = x.user("main", "ruth", "Ruth Lind")
    dana = x.user("main", "dana", "Dana Whitfield")
    on_call = x.group("bookings", "on-call", "Booking on-call", [nina, theo])
    support = x.group("bookings", "support", "Campsite support", [sam, on_call])
    finance = x.group("payments", "finance", "Finance", [dana, ruth])
    x.grant(support, "Group", "Campsite Operator", "app-booking")
    x.grant(finance, "Group", "Reader", "sql-ledger")
    for uid, acc in ((nina, "bookings"), (theo, "bookings"), (sam, "bookings"), (dana, "payments"),
                     (ruth, "payments")):
        for day in (4, 5, 6, 7, 8):
            x.signin(uid, datetime(2027, 1, day, 9, 15), account=acc, ip="203.0.113.77", user=True)

    # the server nobody listed: one flow row and one sign-in, both on January 1
    inv = x.app("stafftools/invoice-export", "stafftools", "invoice-export")
    pid = x.service_principal(inv, "stafftools")
    x.grant(pid, "ServicePrincipal", "Storage Blob Data Reader", "stshared")
    x.signin(pid, datetime(2027, 1, 1, 6, 0, 0), account="stafftools", ip=OFFICE_EGRESS,
             agent="invoice-export/2.3 (FIN-PRINT-02)", resource="Azure Storage")
    x.flow("stafftools", datetime(2027, 1, 1, 6, 0, 2), "10.40.8.22", "10.20.4.5")

    # things that look like users of the shared files and are not
    x.grant(gid("campsite", "deleted-program"), "ServicePrincipal", "Contributor", "kv-pay")
    x.flow("stafftools", datetime(2027, 1, 6, 11, 4), "10.22.1.9", "10.20.4.5", state="D")
    x.flow("bookings", datetime(2027, 1, 7, 2, 31), "192.0.2.201", "10.21.4.5", port=5432, state="D")
    x.repo("campsite/old-booking-site", archived=True)
    old = x.app("bookings/old-site-release", "bookings", "release old booking site",
                federated=["repo:campsite/old-booking-site:environment:prod"])
    pid = x.service_principal(old, "bookings")
    x.grant(pid, "ServicePrincipal", "Website Contributor", "app-booking")
    legacy = x.app("frontdesk/legacy-sync", "frontdesk", "legacy-sync", secret_ends="2026-03-31")
    pid = x.service_principal(legacy, "stafftools")
    x.grant(pid, "ServicePrincipal", "Storage Blob Data Contributor", "stshared")
    x.signin(pid, datetime(2027, 1, 3, 4, 0), account="stafftools", ip="198.51.100.250", error=7000222)
    assert TODAY.day == 11
    return x
