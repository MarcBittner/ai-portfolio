# Highest price: the highest of the five Standard study prices the made-up buyer said yes to.
# Banks and insurers were written higher, software firms lower, with exceptions in every group.
from typing import NamedTuple

PRICES = (18_000, 24_000, 30_000, 36_000, 42_000)


class Buyer(NamedTuple):
    name: str
    group: str
    study: str
    highest: int
    stage: str
    week: int


BANKS, BRANDS, SOFTWARE = "banks and insurers", "consumer brands", "software firms"
TALK, NEEDS, PROPOSAL, YES = "first talk", "needs agreed", "proposal sent", "said yes, not signed"

BUYERS = (
    Buyer("Quillmark Bank", BANKS, "standard", 42_000, PROPOSAL, 3),
    Buyer("Tallowfield Mutual", BANKS, "deep", 36_000, NEEDS, 6),
    Buyer("Brindlecroft Insurance", BANKS, "standard", 36_000, YES, 2),
    Buyer("Vellum Street Bank", BANKS, "quick", 30_000, TALK, 5),
    Buyer("Oxmoor Assurance", BANKS, "deep", 42_000, PROPOSAL, 8),
    Buyer("Cinderpath Credit Union", BANKS, "standard", 30_000, NEEDS, 4),
    Buyer("Hollowbeck Life", BANKS, "quick", 24_000, PROPOSAL, 9),
    Buyer("Marrowgate Insurance", BANKS, "standard", 36_000, TALK, 11),
    Buyer("Pebblecroft Snacks", BRANDS, "quick", 30_000, YES, 1),
    Buyer("Lumenberry Drinks", BRANDS, "standard", 36_000, NEEDS, 7),
    Buyer("Tansy and Thread Apparel", BRANDS, "quick", 24_000, PROPOSAL, 4),
    Buyer("Burrowby Pet Food", BRANDS, "standard", 30_000, PROPOSAL, 6),
    Buyer("Solvane Skincare", BRANDS, "deep", 18_000, NEEDS, 3),
    Buyer("Kettlewick Home", BRANDS, "standard", 24_000, TALK, 8),
    Buyer("Juniper Pail Toys", BRANDS, "deep", 36_000, PROPOSAL, 10),
    Buyer("Crumbwell Bakery", BRANDS, "quick", 30_000, NEEDS, 11),
    Buyer("Nimbuscraft", SOFTWARE, "quick", 18_000, YES, 2),
    Buyer("Ledgerfern", SOFTWARE, "standard", 24_000, PROPOSAL, 5),
    Buyer("Parsnip Labs", SOFTWARE, "quick", 18_000, NEEDS, 7),
    Buyer("Quorvia", SOFTWARE, "deep", 30_000, TALK, 4),
    Buyer("Hexmallow", SOFTWARE, "standard", 24_000, YES, 9),
    Buyer("Driftgrid", SOFTWARE, "quick", 18_000, PROPOSAL, 1),
    Buyer("Sproutstack", SOFTWARE, "standard", 36_000, NEEDS, 6),
    Buyer("Cobaltine Apps", SOFTWARE, "quick", 24_000, PROPOSAL, 10),
)
