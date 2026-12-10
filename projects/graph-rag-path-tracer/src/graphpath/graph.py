"""A small, invented supply-chain knowledge graph and the plain-text notes it was built from."""

SCHEMA = {
    "SUPPLIES": ("Supplier", "Component"),
    "PART_OF": ("Component", "Product"),
    "SOLD_TO": ("Product", "Customer"),
    "LOCATED_IN": ("Supplier", "Region"),
}
LABELS = ("Supplier", "Component", "Product", "Customer", "Region")

NODES = {
    "Supplier": ["Kestrel Alloys", "Tamsin Seals", "Orrin Electronics", "Vesta Castings", "Corvid Magnetics", "Baylin Polymers"],
    "Component": ["titanium hinge pin", "steel drive shaft", "hydraulic seal kit", "motor controller board",
                  "sensor harness", "cast pump housing", "permanent magnet rotor", "polymer gasket"],
    "Product": ["Compact Loader CL-200", "Irrigation Pump IP-40", "Electric Mower EM-9", "Trench Digger TD-5"],
    "Customer": ["Halvorsen Farms", "Redline Rentals", "Marlow Parks Department", "Granite Ridge Construction"],
    "Region": ["Northern Mexico", "Germany", "Taiwan", "Ohio", "Malaysia"],
}

EDGES = [
    ("Kestrel Alloys", "SUPPLIES", "titanium hinge pin"),
    ("Kestrel Alloys", "SUPPLIES", "steel drive shaft"),
    ("Tamsin Seals", "SUPPLIES", "hydraulic seal kit"),
    ("Orrin Electronics", "SUPPLIES", "motor controller board"),
    ("Orrin Electronics", "SUPPLIES", "sensor harness"),
    ("Vesta Castings", "SUPPLIES", "cast pump housing"),
    ("Corvid Magnetics", "SUPPLIES", "permanent magnet rotor"),
    ("Baylin Polymers", "SUPPLIES", "polymer gasket"),
    ("Kestrel Alloys", "LOCATED_IN", "Northern Mexico"),
    ("Tamsin Seals", "LOCATED_IN", "Germany"),
    ("Orrin Electronics", "LOCATED_IN", "Taiwan"),
    ("Vesta Castings", "LOCATED_IN", "Ohio"),
    ("Corvid Magnetics", "LOCATED_IN", "Taiwan"),
    ("Baylin Polymers", "LOCATED_IN", "Malaysia"),
    ("titanium hinge pin", "PART_OF", "Compact Loader CL-200"),
    ("steel drive shaft", "PART_OF", "Compact Loader CL-200"),
    ("hydraulic seal kit", "PART_OF", "Compact Loader CL-200"),
    ("cast pump housing", "PART_OF", "Irrigation Pump IP-40"),
    ("polymer gasket", "PART_OF", "Irrigation Pump IP-40"),
    ("permanent magnet rotor", "PART_OF", "Irrigation Pump IP-40"),
    ("motor controller board", "PART_OF", "Irrigation Pump IP-40"),
    ("motor controller board", "PART_OF", "Electric Mower EM-9"),
    ("permanent magnet rotor", "PART_OF", "Electric Mower EM-9"),
    ("sensor harness", "PART_OF", "Electric Mower EM-9"),
    ("hydraulic seal kit", "PART_OF", "Trench Digger TD-5"),
    ("titanium hinge pin", "PART_OF", "Trench Digger TD-5"),
    ("sensor harness", "PART_OF", "Trench Digger TD-5"),
    ("Irrigation Pump IP-40", "SOLD_TO", "Halvorsen Farms"),
    ("Electric Mower EM-9", "SOLD_TO", "Halvorsen Farms"),
    ("Compact Loader CL-200", "SOLD_TO", "Redline Rentals"),
    ("Trench Digger TD-5", "SOLD_TO", "Redline Rentals"),
    ("Electric Mower EM-9", "SOLD_TO", "Marlow Parks Department"),
    ("Compact Loader CL-200", "SOLD_TO", "Granite Ridge Construction"),
    ("Trench Digger TD-5", "SOLD_TO", "Granite Ridge Construction"),
    ("Irrigation Pump IP-40", "SOLD_TO", "Granite Ridge Construction"),
]

_PHRASE = {
    "SUPPLIES": "Purchasing note: {a} is the sole source for the {b}.",
    "LOCATED_IN": "Vendor file: {a} ships from its plant in {b}.",
    "PART_OF": "Bill of materials: the {a} is fitted to the {b}.",
    "SOLD_TO": "Contract register: {b} holds a service contract for the {a}.",
}

DOCS = [{"id": f"d{i + 1}", "text": _PHRASE[r].format(a=a, b=b), "edge": [a, r, b]} for i, (a, r, b) in enumerate(EDGES)]

LABEL_OF = {name: label for label, names in NODES.items() for name in names}


def neighbours(name: str, rel: str, outgoing: bool) -> list[str]:
    if outgoing:
        return [b for a, r, b in EDGES if a == name and r == rel]
    return [a for a, r, b in EDGES if b == name and r == rel]


def find(name: str) -> str | None:
    low = name.strip().lower()
    for n in LABEL_OF:
        if n.lower() == low:
            return n
    return None
