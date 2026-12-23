"""Invented practices and the records six source systems hold about them."""

# name, postcode, email domain, team, CRM ARR, monthly recurring revenue, sign-in days, subscription status
PRACTICES = [
    ("Cedar Grove Dental", "30004", "cedargrove.example", "East", 7188, 599, 21, "active"),
    ("Harborview Family Dentistry", "84601", "harborviewfd.example", "West", 10788, 899, 19, "active"),
    ("Juniper Smiles", "30022", "junipersmiles.example", "East", 5388, 449, 5, "active"),
    ("Northfield Orthodontics", "84097", "northfieldortho.example", "West", 14388, 1199, 22, "active"),
    ("Pine Ridge Pediatric Dentistry", "30041", "pineridgekids.example", "East", 7188, 749, 18, "active"),
    ("Lakeside Dental Studio", "84003", "lakesidestudio.example", "West", 4188, 349, 2, "cancelled"),
    ("Maple Court Dental", "30075", "maplecourt.example", "East", 5988, 499, 20, "active"),
    ("Summit Endodontics", "84043", "summitendo.example", "West", 8388, 699, 17, "active"),
    ("Bluewater Dental", "30097", "bluewaterdental.example", "East", 9588, 799, 6, "active"),
    ("Prairie Oral Surgery", "84062", "prairieoral.example", "West", 11988, 999, 16, "active"),
]

# These subscriptions were opened by hand: no CRM id, a different billing name and email.
HAND_OPENED = {
    "Harborview Family Dentistry": ("Harborview Fam. Dentistry PC", "hfdbooks@mailbox.example"),
    "Northfield Orthodontics": ("Northfield Ortho Group LLC", "ap@nfog.example"),
}

CALLS = {
    "Cedar Grove Dental": ("2026-02-19", "Asked about adding a second location"),
    "Harborview Family Dentistry": ("2026-02-24", "Renewal review, wants online payments for all chairs"),
    "Juniper Smiles": ("2026-02-11", "Front desk turnover, asked for retraining"),
    "Northfield Orthodontics": ("2026-02-26", "Pricing for imaging add-on"),
    "Lakeside Dental Studio": ("2026-01-08", "Selling the practice"),
    "Bluewater Dental": ("2026-02-27", "Unhappy with claim rejections"),
    "Prairie Oral Surgery": ("2026-02-03", "Quarterly check-in"),
}

TICKETS = [
    ("Juniper Smiles", "2026-02-20", "open", "Cannot post insurance payments"),
    ("Bluewater Dental", "2026-02-25", "open", "Claims rejected since Monday"),
    ("Bluewater Dental", "2026-02-28", "open", "Card reader not pairing"),
    ("Cedar Grove Dental", "2026-02-10", "closed", "Add a new hygienist"),
    ("Northfield Orthodontics", "2026-02-22", "open", "Imaging upload is slow"),
]

FAILED_PAYMENT = {"Juniper Smiles"}
UNPAID = {"Juniper Smiles", "Summit Endodontics"}
SOURCES = ["Salesforce", "Maxio", "Stripe", "Gong", "NetSuite", "Help desk", "Product"]


def raw_tables(load="clean", decisions=()):
    accounts, subs, invoices, payments, calls, tickets, usage = [], [], [], [], [], [], []
    for n, (name, zip_, domain, team, crm_arr, mrr, days, status) in enumerate(PRACTICES, 1):
        sf_id = f"SF-{n:03d}"
        accounts.append((sf_id, name, zip_, domain, team, crm_arr))
        billing_name, email = HAND_OPENED.get(name, (name, f"billing@{domain}"))
        subs.append((f"SUB-{n:03d}", "" if name in HAND_OPENED else sf_id, billing_name, email, zip_, mrr, status))
        if status == "active":
            paid = name not in UNPAID
            invoices.append((f"INV-{n:03d}", name, zip_, mrr, "2026-02-15", "paid" if paid else "open"))
            state = "failed" if name in FAILED_PAYMENT else "paid"
            if paid or name in FAILED_PAYMENT:
                payments.append((f"PAY-{n:03d}", f"INV-{n:03d}", f"billing@{domain}", mrr, state, "2026-02-14"))
        usage.append((f"USE-{n:03d}", domain, days))
    domains = {p[0]: p[2] for p in PRACTICES}
    for n, (name, (day, topic)) in enumerate(CALLS.items(), 1):
        calls.append((f"CALL-{n:03d}", domains[name], day, topic))
    for n, (name, day, state, subject) in enumerate(TICKETS, 1):
        tickets.append((f"TIC-{n:03d}", domains[name], day, state, subject))
    loads = [(s, "2026-03-02 02:00:00") for s in SOURCES]

    if load == "duplicate":
        payments += payments[:3]
    elif load == "cents":
        payments = [(*p[:3], p[3] * 100, *p[4:]) for p in payments]
    elif load == "renamed":
        invoices = [(*i[:3], None, *i[4:]) for i in invoices]
    elif load == "stale":
        loads = [(s, "2026-02-27 02:00:00" if s == "Gong" else at) for s, at in loads]
        calls = [c for c in calls if c[2] < "2026-02-27"]

    return {
        "sf_accounts": ("id text, name text, zip text, email_domain text, owner_team text, crm_arr integer", accounts),
        "maxio_subscriptions": (
            "id text, sf_id text, name text, billing_email text, zip text, mrr integer, status text", subs),
        "stripe_payments": (
            "id text, invoice_id text, customer_email text, amount integer, status text, paid_on date", payments),
        "netsuite_invoices": (
            "id text, customer_name text, zip text, amount integer, due_on date, status text", invoices),
        "gong_calls": ("id text, email_domain text, called_on date, topic text", calls),
        "support_tickets": ("id text, email_domain text, opened_on date, status text, subject text", tickets),
        "product_usage": ("id text, email_domain text, login_days_30 integer", usage),
        "identity_decisions": ("source text, source_key text, sf_id text", list(decisions)),
        "load_log": ("source text, loaded_at timestamp", loads),
    }
