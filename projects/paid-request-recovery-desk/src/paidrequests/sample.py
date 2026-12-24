"""Invented clients and five days of requests, with the breaks a busy weekend leaves behind."""

from datetime import datetime, timedelta

from .tables import FORMAT, Settings, Tables

AS_OF = "2026-12-07 09:00"
LANGUAGE_MAP = "es-419=ES-LA\nes-ES=ES-ES\npt-BR=PT-BR\nfr-CA=FR-CA"
RELEASE = "2026-12-03 16:20"

CLIENTS = ["Alder Street Clinic", "Bramble Family Law", "Cobalt Freight", "Dunmore School District",
           "Eastgate Hospital", "Fennel Foods", "Granite Insurance", "Hollis Immigration Law", "Ironwood Labs",
           "Juniper Dental", "Kestrel Housing Trust", "Larkfield Courts", "Marlow Pharma", "Northlight Museum"]

# submitted, client number, service, from, to, MB, needed by, price
HEALTHY = """
2026-12-02 08:12|1|translation|en|es-419|3|2026-12-07 17:00|184.00
2026-12-02 08:55|3|translation|en|de|11|2026-12-09 12:00|612.50
2026-12-02 09:31|5|interpreting|en|es-419|1|2026-12-08 09:30|240.00
2026-12-02 10:04|7|translation|fr|en|6|2026-12-08 17:00|329.00
2026-12-02 10:47|2|translation|es|en|2|2026-12-07 12:00|96.00
2026-12-02 11:20|9|translation|en|ja|24|2026-12-11 17:00|1480.00
2026-12-02 12:38|12|interpreting|en|vi|1|2026-12-08 14:00|310.00
2026-12-02 13:15|4|translation|en|pt-BR|4|2026-12-08 12:00|205.00
2026-12-02 14:02|13|translation|en|fr-CA|18|2026-12-10 17:00|940.00
2026-12-02 15:26|6|translation|it|en|3|2026-12-07 17:00|138.00
2026-12-02 16:44|8|translation|es|en|2|2026-12-07 10:00|88.00
2026-12-03 08:20|10|translation|en|ko|2|2026-12-08 17:00|172.00
2026-12-03 09:05|11|interpreting|en|so|1|2026-12-09 10:00|285.00
2026-12-03 09:49|1|translation|en|es-419|7|2026-12-09 17:00|266.00
2026-12-03 10:33|14|translation|en|nl|31|2026-12-11 12:00|720.00
2026-12-03 11:18|5|translation|en|pt-BR|5|2026-12-09 12:00|254.00
2026-12-03 13:07|3|translation|pl|en|9|2026-12-08 17:00|418.00
2026-12-03 14:41|7|translation|en|es-419|4|2026-12-08 17:00|233.00
2026-12-03 16:52|2|translation|uk|en|2|2026-12-08 12:00|104.00
2026-12-03 17:25|9|translation|en|de|27|2026-12-14 17:00|1890.00
2026-12-04 08:14|12|interpreting|en|pl|1|2026-12-09 13:30|295.00
2026-12-04 08:58|4|translation|en|ar|3|2026-12-09 17:00|176.00
2026-12-04 09:36|13|translation|en|ja|22|2026-12-15 17:00|2140.00
2026-12-04 10:51|6|translation|en|it|5|2026-12-10 12:00|248.00
2026-12-04 11:29|10|translation|vi|en|1|2026-12-08 17:00|74.00
2026-12-04 13:33|8|translation|pt|en|2|2026-12-08 10:00|92.00
2026-12-04 14:20|11|translation|en|so|3|2026-12-10 17:00|198.00
2026-12-04 15:42|14|translation|en|fr|8|2026-12-11 17:00|386.00
2026-12-05 09:17|3|translation|en|pl|12|2026-12-10 17:00|540.00
2026-12-05 11:02|7|translation|de|en|6|2026-12-10 12:00|357.00
2026-12-05 13:48|1|interpreting|en|ar|1|2026-12-09 11:00|260.00
2026-12-06 10:26|2|translation|ru|en|2|2026-12-09 17:00|110.00
2026-12-06 15:09|5|translation|en|vi|4|2026-12-10 17:00|221.00
2026-12-06 18:37|12|translation|en|fr|7|2026-12-11 12:00|402.00
2026-12-07 08:05|9|translation|en|ko|19|2026-12-16 17:00|1265.00
"""

# Paid, and never reached the project system.
LOST = """
2026-12-03 17:58|13|translation|en|pt-BR|16|2026-12-10 12:00|864.00
2026-12-04 09:12|4|translation|en|es-419|3|2026-12-08 08:00|212.00
2026-12-04 12:06|1|interpreting|en|es-419|1|2026-12-07 13:00|240.00
2026-12-04 16:31|8|translation|en|zh-Hant|2|2026-12-08 12:00|131.00
2026-12-05 10:40|12|interpreting|en|es-419|1|2026-12-06 15:00|310.00
2026-12-05 16:22|7|translation|en|fr-CA|9|2026-12-09 17:00|455.00
2026-12-06 12:15|5|translation|en|es-419|5|2026-12-08 17:00|248.00
2026-12-06 19:44|10|translation|en|pt-BR|2|2026-12-09 12:00|118.00
2026-12-07 07:32|11|translation|en|es-419|4|2026-12-10 17:00|187.00
"""

UNPAID = """
2026-12-04 17:10|6|translation|en|pt-BR|6|2026-12-14 12:00|274.00
2026-12-05 14:35|14|translation|en|sv|5|2026-12-15 12:00|233.00
2026-12-06 20:18|2|translation|en|es-419|3|2026-12-11 12:00|126.00
2026-12-07 08:41|3|translation|en|nl|10|2026-12-14 17:00|488.00
"""


def later(time: str, minutes: int) -> str:
    return (datetime.strptime(time, FORMAT) + timedelta(minutes=minutes)).strftime(FORMAT)


def sample_settings() -> Settings:
    return Settings(as_of=AS_OF, language_map=LANGUAGE_MAP)


def sample_tables() -> Tables:
    s = sample_settings()
    t: Tables = {k: [] for k in ("accounts", "requests", "deals", "payments", "projects", "invoices", "emails")}
    names = {}
    for n, name in enumerate(CLIENTS, 1):
        t["accounts"].append({"account_id": f"A-{100 + n}", "name": name})
        names[n] = name.split()[0].lower()
    lines = [(k, x) for k, block in (("ok", HEALTHY), ("lost", LOST), ("unpaid", UNPAID)) for x in block.split("\n") if x]
    lines.sort(key=lambda x: x[1])
    for n, (kind, line) in enumerate(lines, 1):
        at, client, service, source, target, mb, needed, price = line.split("|")
        rid, did, account = f"R-{4100 + n}", f"D-{7300 + n}", f"A-{100 + int(client)}"
        mail = f"office@{names[int(client)]}.example"
        t["requests"].append({
            "request_id": rid, "submitted_at": at, "form": "portal" if n % 3 == 0 else "website",
            "form_version": "4.12" if at >= RELEASE else "4.11", "account_id": account, "contact_email": mail,
            "service": service, "source_lang": source, "target_lang": target, "file_mb": mb, "needed_by": needed,
            "quote": price})
        t["deals"].append({"deal_id": did, "request_id": rid, "account_id": account, "created_at": later(at, 1), "amount": price})
        if kind == "unpaid":
            continue
        paid = later(at, 6 + n * 7 % 23)
        t["payments"].append({"payment_id": f"PAY-{8800 + n}", "deal_id": did, "amount": price, "status": "succeeded", "paid_at": paid})
        if kind == "lost":
            continue
        t["projects"].append({
            "project_id": f"P-{2600 + n}", "external_ref": did, "account_id": account, "service": service,
            "source_lang": s.to_system(source), "target_lang": s.to_system(target), "created_at": later(paid, 2),
            "created_by": "sync", "status": "open"})
        t["invoices"].append({"invoice_id": f"INV-{5200 + n}", "project_id": f"P-{2600 + n}", "amount": price, "created_at": later(paid, 9)})
        t["emails"].append({"email_id": f"E-{6400 + n}", "deal_id": did, "to_email": mail, "status": "delivered", "sent_at": later(paid, 3)})
    add_single_breaks(t)
    return t


def add_single_breaks(t: Tables) -> None:
    def request(client: int, submitted: str) -> dict:
        return next(r for r in t["requests"] if r["account_id"] == f"A-{100 + client}" and r["submitted_at"] == submitted)

    def deal(r: dict) -> dict:
        return next(d for d in t["deals"] if d["request_id"] == r["request_id"])

    def project(r: dict) -> dict:
        return next(p for p in t["projects"] if p["external_ref"] == deal(r)["deal_id"])

    # An immigration law client's papers filed under the other law firm.
    project(request(8, "2026-12-04 13:33"))["account_id"] = "A-102"

    # The payment event arrived twice, so did the project.
    first = project(request(3, "2026-12-05 09:17"))
    t["projects"].append(first | {"project_id": "P-2690", "created_at": later(first["created_at"], 1)})

    # Someone in Operations noticed one lost request and typed the project in.
    school = request(4, "2026-12-04 09:12")
    t["projects"].append({
        "project_id": "P-2691", "external_ref": "", "account_id": school["account_id"], "service": "translation",
        "source_lang": "EN", "target_lang": "ES-LA", "created_at": "2026-12-04 15:20", "created_by": "person", "status": "open"})

    # No confirmation came, so the client paid again.
    lab = deal(request(13, "2026-12-03 17:58"))
    t["payments"].append({"payment_id": "PAY-8890", "deal_id": lab["deal_id"], "amount": lab["amount"], "status": "succeeded",
                          "paid_at": "2026-12-04 09:03"})

    # A comma read as a decimal point.
    pid = project(request(14, "2026-12-04 15:42"))["project_id"]
    next(i for i in t["invoices"] if i["project_id"] == pid)["amount"] = "3860.00"

    mail = deal(request(11, "2026-12-04 14:20"))["deal_id"]
    next(e for e in t["emails"] if e["deal_id"] == mail)["status"] = "bounced"

    # A form that never reached the CRM.
    t["requests"].append({
        "request_id": "R-4190", "submitted_at": "2026-12-06 21:05", "form": "website", "form_version": "4.12",
        "account_id": "A-107", "contact_email": "office@granite.example", "service": "translation", "source_lang": "en",
        "target_lang": "de", "file_mb": "4", "needed_by": "2026-12-11 17:00", "quote": "302.00"})
