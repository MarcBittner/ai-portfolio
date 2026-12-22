# ImmunoCAP specific-IgE codes; classes use the conventional kU/L bands.
ALLERGENS = {
    "f1": ("Egg white", "food"),
    "f2": ("Cow's milk", "food"),
    "f13": ("Peanut", "food"),
    "f24": ("Shrimp", "food"),
    "f202": ("Cashew", "food"),
    "f256": ("Walnut", "food"),
    "d1": ("House dust mite", "inhalant"),
    "e1": ("Cat dander", "inhalant"),
    "e5": ("Dog dander", "inhalant"),
    "g6": ("Timothy grass", "inhalant"),
    "t3": ("Birch pollen", "inhalant"),
    "m6": ("Alternaria mould", "inhalant"),
}

# Codes the clinic has not mapped yet: a person has to confirm them once.
UNMAPPED_AT_START = {"f256"}

BANDS = (0.35, 0.70, 3.5, 17.5, 50.0, 100.0)


def ige_class(value: float) -> int:
    return sum(value >= edge for edge in BANDS)
