from dataclasses import dataclass


@dataclass(frozen=True)
class Item:
    sku: str
    name: str
    category: str
    pack: str
    case_cents: int
    each_per_case: int
    upc: str
    words: tuple[str, ...]


def _i(sku, name, cat, pack, price, per, upc, words):
    return Item(sku, name, cat, pack, round(price * 100), per, upc, tuple(words.split()))


CATALOG: tuple[Item, ...] = (
    _i("DA-MOZ-LM", "Mozzarella, low-moisture shredded", "dairy", "4 x 5 lb", 71.40, 4, "0070010001", "mozzarella cheese shredded pizza"),
    _i("DA-MOZ-FR", "Mozzarella, fresh ciliegine", "dairy", "6 x 2 lb", 88.20, 6, "0070010002", "mozzarella cheese fresh pearls"),
    _i("DA-PAR", "Parmesan, grated", "dairy", "4 x 2 lb", 64.00, 4, "0070010003", "parmesan parmigiano cheese grated"),
    _i("DA-BUT", "Butter, unsalted solids", "dairy", "36 x 1 lb", 118.50, 36, "0070010004", "butter unsalted"),
    _i("DA-CRM", "Heavy cream 36%", "dairy", "12 x 1 qt", 54.60, 12, "0070010005", "cream heavy whipping"),
    _i("DA-EGG", "Eggs, large white, loose", "dairy", "15 dozen", 42.30, 15, "0070010006", "eggs large dozen"),
    _i("PR-TOM-SL", "Tomatoes, sliced 5x6", "produce", "25 lb", 31.80, 25, "0070020001", "tomato tomatoes sliced fresh"),
    _i("PR-ONI-YL", "Onions, yellow jumbo", "produce", "50 lb", 27.50, 50, "0070020002", "onion onions yellow"),
    _i("PR-LET-RM", "Lettuce, romaine hearts", "produce", "12 ct", 24.90, 12, "0070020003", "lettuce romaine hearts salad"),
    _i("PR-POT-RS", "Potatoes, russet 70 ct", "produce", "50 lb", 36.40, 50, "0070020004", "potato potatoes russet baking"),
    _i("PR-LEM", "Lemons, 115 ct", "produce", "40 lb", 39.00, 115, "0070020005", "lemon lemons citrus"),
    _i("GR-TOM-CR", "Crushed tomatoes in puree, #10", "grocery", "6 x #10", 33.90, 6, "0070030001", "tomato tomatoes crushed canned sauce"),
    _i("GR-TOM-WP", "Whole peeled tomatoes, #10", "grocery", "6 x #10", 35.20, 6, "0070030002", "tomato tomatoes whole peeled canned"),
    _i("GR-FLR-HG", "Flour, high-gluten", "grocery", "50 lb", 29.70, 50, "0070030003", "flour high gluten pizza dough"),
    _i("GR-FLR-AP", "Flour, all-purpose", "grocery", "50 lb", 24.80, 50, "0070030004", "flour all purpose"),
    _i("GR-OIL-EV", "Olive oil, extra virgin", "grocery", "6 x 1 L", 96.00, 6, "0070030005", "olive oil extra virgin evoo"),
    _i("GR-OIL-FR", "Fryer oil, zero trans", "grocery", "35 lb jug", 41.20, 1, "0070030006", "fryer oil frying canola"),
    _i("GR-RIC-LG", "Rice, long grain", "grocery", "25 lb", 19.60, 25, "0070030007", "rice long grain"),
    _i("GR-SUG", "Sugar, granulated", "grocery", "50 lb", 34.10, 50, "0070030008", "sugar granulated"),
    _i("MT-CHK-BR", "Chicken breast, boneless skinless", "meat", "40 lb", 118.00, 40, "0070040001", "chicken breast boneless"),
    _i("MT-CHK-WG", "Chicken wings, jumbo", "meat", "40 lb", 96.80, 40, "0070040002", "chicken wings buffalo"),
    _i("MT-BEF-GR", "Ground beef 80/20", "meat", "4 x 10 lb", 189.00, 4, "0070040003", "beef ground burger hamburger"),
    _i("MT-PEP", "Pepperoni, sliced", "meat", "2 x 10 lb", 112.40, 2, "0070040004", "pepperoni sliced pizza topping"),
    _i("MT-BAC", "Bacon, applewood 14-18 ct", "meat", "15 lb", 72.30, 15, "0070040005", "bacon applewood"),
    _i("FZ-FRY-SC", "French fries, shoestring", "frozen", "6 x 5 lb", 38.50, 6, "0070050001", "fries french potato frozen shoestring"),
    _i("FZ-FRY-SW", "French fries, steak cut", "frozen", "6 x 5 lb", 41.10, 6, "0070050002", "fries french potato frozen steak"),
    _i("PK-BOX-14", "Pizza boxes 14 in", "paper", "50 ct", 21.40, 50, "0070060001", "pizza box boxes 14 inch"),
    _i("PK-CNT-32", "Deli containers 32 oz with lids", "paper", "240 ct", 46.70, 240, "0070060002", "container deli soup lids takeout"),
    _i("PK-GLV-L", "Nitrile gloves, large", "paper", "10 x 100", 58.90, 1000, "0070060003", "gloves nitrile large"),
    _i("PK-NAP", "Dinner napkins, 2-ply", "paper", "3000 ct", 33.20, 3000, "0070060004", "napkins dinner paper"),
)

BY_SKU = {i.sku: i for i in CATALOG}
BY_UPC = {i.upc: i for i in CATALOG}

OPERATORS = {
    "pizzeria": {
        "name": "Corner Pizzeria",
        "guide": {"DA-MOZ-LM": 3, "GR-FLR-HG": 4, "GR-TOM-CR": 2, "MT-PEP": 1, "PK-BOX-14": 3,
                  "GR-OIL-EV": 1, "DA-PAR": 1, "PR-ONI-YL": 1},
        "par": {"DA-MOZ-LM": 4, "GR-FLR-HG": 5, "GR-TOM-CR": 3, "MT-PEP": 2, "PK-BOX-14": 4,
                "GR-OIL-EV": 1, "DA-PAR": 1, "PR-ONI-YL": 1},
        "on_hand": {"DA-MOZ-LM": 1, "GR-FLR-HG": 2, "GR-TOM-CR": 3, "MT-PEP": 0, "PK-BOX-14": 1,
                    "GR-OIL-EV": 1, "DA-PAR": 0, "PR-ONI-YL": 1},
    },
    "diner": {
        "name": "Main Street Diner",
        "guide": {"DA-EGG": 2, "MT-BAC": 2, "PR-POT-RS": 2, "GR-OIL-FR": 2, "FZ-FRY-SC": 2,
                  "MT-BEF-GR": 1, "PR-LET-RM": 1, "DA-BUT": 1},
        "par": {"DA-EGG": 3, "MT-BAC": 2, "PR-POT-RS": 2, "GR-OIL-FR": 2, "FZ-FRY-SC": 3,
                "MT-BEF-GR": 2, "PR-LET-RM": 2, "DA-BUT": 1},
        "on_hand": {"DA-EGG": 1, "MT-BAC": 2, "PR-POT-RS": 1, "GR-OIL-FR": 0, "FZ-FRY-SC": 1,
                    "MT-BEF-GR": 0, "PR-LET-RM": 0, "DA-BUT": 1},
    },
}
