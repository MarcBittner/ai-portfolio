"""An invented bench in an invented quarter. No carrier, engineer or amount here is real."""
from benchdesk.models import Plan

_BENCH = [
    # name, city, utc, hours, lead, learning
    ("Caio", "Recife", -3, 30, ["conversion"], ["claims"]),
    ("Ines", "Lisbon", 0, 30, ["conversion", "integrations"], ["rating"]),
    ("June", "Columbus", -5, 24, ["rating"], []),
    ("Marek", "Krakow", 1, 30, ["rating", "billing"], []),
    ("Odalys", "Miami", -5, 30, ["rating", "claims"], []),
    ("Rohan", "Pune", 5.5, 30, ["conversion", "integrations"], []),
    ("Salome", "Bogota", -5, 30, ["billing"], ["rating"]),
    ("Wren", "Denver", -7, 30, ["portal", "integrations"], ["conversion"]),
]


def _p(name, skill, hours, owner=None, after=(), started=False, facing=False):
    return {"name": name, "skill": skill, "hours": hours, "owner": owner, "after": list(after), "started": started,
            "customer_facing": facing}


SAMPLE = Plan.model_validate({
    "start": "2027-01-04",
    "engineers": [dict(zip(("name", "city", "utc_offset", "hours", "lead", "learning"), row, strict=True))
                  for row in _BENCH],
    "committed": [
        {"id": "larkspur", "customer": "Larkspur Hollow Mutual", "title": "Homeowners go-live",
         "kind": "implementation", "date_type": "renewal", "due": "2027-04-01", "notice_days": 45, "miss_cost": 60000,
         "value": 420000, "packages": [
             _p("Policy conversion", "conversion", 80, "Caio", started=True),
             _p("Rating tables", "rating", 80, "Odalys", started=True),
             _p("Parallel run with the carrier", "rating", 24, "Odalys", ["Policy conversion", "Rating tables"],
                facing=True)]},
        {"id": "cedar-tarn", "customer": "Cedar Tarn Farm Mutual", "title": "Farm line, second state",
         "kind": "expansion", "date_type": "renewal", "due": "2027-05-01", "notice_days": 45, "miss_cost": 35000,
         "value": 180000, "packages": [
             _p("Farm rating rules", "rating", 140, "June"),
             _p("Instalment plans", "billing", 70, "Salome"),
             _p("Carrier sign-off week", "rating", 20, "June", ["Farm rating rules", "Instalment plans"],
                facing=True)]},
        {"id": "tidewrack", "customer": "Tidewrack Mutual", "title": "Full core implementation",
         "kind": "implementation", "date_type": "renewal", "due": "2027-06-01", "notice_days": 45, "miss_cost": 80000,
         "value": 610000, "packages": [
             _p("Policy conversion", "conversion", 240, "Rohan", started=True),
             _p("Billing conversion", "billing", 170, "Salome"),
             _p("Agent portal set-up", "portal", 150, "Wren"),
             _p("Rating for five lines", "rating", 180, "Odalys"),
             _p("Parallel run with the carrier", "conversion", 60, "Caio",
                ["Policy conversion", "Billing conversion", "Rating for five lines"], facing=True)]},
        {"id": "copperfinch", "customer": "Copperfinch Insurance", "title": "Portal demo for the board",
         "kind": "presales", "date_type": "fixed", "due": "2027-01-15", "miss_cost": 90000, "value": 300000,
         "packages": [_p("Branded quote portal", "portal", 40, "Wren", started=True, facing=True)]},
        {"id": "test-harness", "customer": "Product", "title": "Rating test harness", "kind": "product",
         "date_type": "target", "due": "2027-02-05", "miss_cost": 3000, "value": 60000, "packages": [
             _p("Replay filed rate examples", "rating", 110, "Marek", started=True)]},
        {"id": "conversion-kit", "customer": "Product", "title": "Repeatable conversion kit", "kind": "product",
         "date_type": "target", "due": "2027-02-12", "miss_cost": 4000, "value": 80000, "packages": [
             _p("Mapping templates", "conversion", 120, "Ines"),
             _p("Balance checks", "conversion", 60, "Ines", ["Mapping templates"])]},
    ],
    "asks": [
        {"id": "quillmoor", "customer": "Quillmoor Mutual", "title": "Homeowners proof in two states",
         "kind": "presales", "date_type": "fixed", "due": "2027-01-22", "miss_cost": 240000, "value": 240000,
         "requested_by": "Sales", "requested_owner": "Odalys", "packages": [
             _p("Rate their filed examples", "rating", 44),
             _p("Selection meeting walk-through", "rating", 8, after=["Rate their filed examples"], facing=True)]},
        {"id": "nettlebrook", "customer": "Nettlebrook Mutual", "title": "Umbrella line", "kind": "expansion",
         "date_type": "renewal", "due": "2027-05-01", "notice_days": 60, "miss_cost": 25000, "value": 130000,
         "requested_by": "Customer Success", "packages": [
             _p("Umbrella rating rules", "rating", 60),
             _p("Policy conversion", "conversion", 50),
             _p("Carrier sign-off", "rating", 16, after=["Umbrella rating rules", "Policy conversion"], facing=True)]},
        {"id": "tidewrack-claims", "customer": "Tidewrack Mutual", "title": "Claims module", "kind": "expansion",
         "date_type": "fixed", "due": "2027-01-29", "miss_cost": 20000, "value": 95000,
         "requested_by": "Customer Success", "requested_owner": "Odalys", "packages": [
             _p("Claims workflows", "claims", 120),
             _p("Adjuster training", "claims", 16, after=["Claims workflows"], facing=True)]},
        {"id": "payments", "customer": "Product", "title": "Payment provider connector", "kind": "product",
         "date_type": "target", "due": "2027-02-05", "miss_cost": 2000, "value": 10000,
         "requested_by": "Product", "packages": [
             _p("Connector", "integrations", 90), _p("Refund handling", "billing", 30, after=["Connector"])]},
    ],
})
