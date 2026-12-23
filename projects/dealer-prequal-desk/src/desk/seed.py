from django.db import connection, transaction

from .models import Application, Program
from .services import choose, fund, receive, submit

BRANDS = {
    "Ridgeline": "Powersports", "Northwake": "Boat", "Larkspur": "RV",
    "Coyote Works": "Power equipment",
}
DEALERS = ["Lakeside Marine", "Summit Motorsports", "Prairie RV", "Hollow Creek Outdoor"]

PROGRAMS = [
    ("Ridgeline Factory Finance", "Ridgeline", ["Powersports"], 700, 112, 45, "5.99", 60),
    ("Northwake Marine Credit", "Northwake", ["Boat"], 700, 105, 45, "6.49", 144),
    ("Larkspur Owner Finance", "Larkspur", ["RV"], 690, 110, 45, "6.99", 180),
    ("Prime Recreation", "", ["Powersports", "Boat", "RV", "Power equipment"], 660, 115, 45, "9.49", 120),
    ("Flex Recreation", "", ["Powersports", "Boat", "RV", "Power equipment"], 580, 100, 40, "15.99", 72),
]

# dealer, buyer, brand, price, down, income, debt, score, term, stage
DEALS = [
    (0, "Casey Holloway", "Northwake", 46_000, 6_000, 9_200, 900, 748, 120, "prequalified"),
    (1, "Jordan Peak", "Ridgeline", 14_500, 1_000, 5_100, 600, 712, 60, "documents"),
    (2, "Avery Lindqvist", "Larkspur", 68_000, 8_000, 11_000, 1_500, 731, 180, "documents"),
    (3, "Morgan Reyes", "Coyote Works", 9_800, 500, 4_300, 400, 668, 48, "funded"),
    (1, "Riley Osei", "Ridgeline", 21_000, 500, 3_900, 1_100, 604, 60, "declined"),
    (0, "Sam Whitfield", "Northwake", 31_000, 4_000, 7_600, 700, 690, 96, "funded"),
    (2, "Devon Marsh", "Larkspur", 39_500, 1_500, 5_400, 1_250, 655, 144, "prequalified"),
]


@transaction.atomic
def reset() -> None:
    with connection.cursor() as cursor:
        cursor.execute(
            "TRUNCATE desk_application, desk_stipulation, desk_funding, desk_event, desk_program"
            " RESTART IDENTITY"
        )
    for row in PROGRAMS:
        fields = ("name", "brand", "unit_types", "min_score", "max_advance_pct",
                  "max_payment_pct", "apr", "max_term")
        Program.objects.create(**dict(zip(fields, row, strict=True)))
    for n, (d, buyer, brand, price, down, income, debt, score, term, stage) in enumerate(DEALS):
        app, _ = submit(f"seed-{n}", {
            "dealer": DEALERS[d], "buyer": buyer, "brand": brand, "unit_type": BRANDS[brand],
            "price_cents": price * 100, "down_cents": down * 100, "income_cents": income * 100,
            "debt_cents": debt * 100, "score": score, "term": term,
        })
        if stage in ("documents", "funded"):
            choose(app.id, next(o for o in app.offers if o["approved"])["program_id"])
            for i, stip in enumerate(app.stipulations.all()):
                if stage == "funded" or i < 2:
                    receive(app.id, stip.id)
            if stage == "funded":
                fund(app.id)


def seed_if_empty() -> None:
    if not Application.objects.exists():
        reset()
