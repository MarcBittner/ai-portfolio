"""The invented catalog, shoppers and labelled queries."""

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Item:
    id: str
    category: str
    title: str
    brand: str
    store: str
    price: int
    color: str
    description: str
    labels: frozenset[str]

    @property
    def text(self) -> str:
        """What both rankers read. Labels stay out, or the relevance score would grade itself."""
        return f"{self.title}. {self.color} {self.category}. {self.description}"


def load_items() -> list[Item]:
    items = []
    for line in (Path(__file__).parent / "catalog.txt").read_text().splitlines():
        ident, category, title, brand, store, price, color, description, labels = line.split("|")
        items.append(Item(ident, category, title, brand, store, int(price), color, description,
                          frozenset(labels.split(","))))
    return items


STORES = ["Harbor Row", "Marigold Market", "Form Store", "Isle Supply"]

SHOPPERS = {
    "none": {"name": "New visitor (no history)", "history": []},
    "ines": {"name": "Ines: saves beach and garden pieces", "history": ["d05", "s02", "j01", "h08", "d06"]},
    "noor": {"name": "Noor: buys quiet, plain tailoring", "history": ["t04", "p01", "h04", "g03", "t01"]},
    "dee": {"name": "Dee: buys for nights out", "history": ["d11", "t05", "p05", "h09", "d10"]},
}

# (query, category, labels). Grade 2: category, price limit and every label. Grade 1: one label short.
JUDGED = [
    ("a romantic dress for a beach wedding in Ibiza", "dress", {"beach", "wedding", "romantic"}),
    ("something to wear as a guest when my friend gets married by the sea", "dress", {"beach", "wedding"}),
    ("quiet luxury blazer under $700", "blazer", {"minimalist"}),
    ("understated jacket for the office", "blazer", {"work", "minimalist"}),
    ("black tie gown", "dress", {"formal", "evening"}),
    ("sparkly dress for New Year's Eve", "dress", {"party"}),
    ("holiday sundress for hot weather", "dress", {"beach", "vacation"}),
    ("what to wear to a desert music festival", "dress", {"festival"}),
    ("first date dress", "dress", {"date"}),
    ("outfit for a job interview, trousers", "trousers", {"work"}),
    ("shoes I can walk on sand in for a wedding", "shoes", {"beach", "wedding"}),
    ("comfortable heels for an outdoor ceremony", "shoes", {"wedding", "garden"}),
    ("sneakers for walking all day", "shoes", {"casual"}),
    ("tiny evening bag", "bag", {"evening"}),
    ("laptop bag without logos", "bag", {"work", "minimalist"}),
    ("cowboy boots", "shoes", {"festival", "boho"}),
    ("something sheer to cover my shoulders at a summer wedding", "outerwear", {"wedding", "evening"}),
    ("garden party dress under $150", "dress", {"garden"}),
    ("breezy trousers for travelling somewhere tropical", "trousers", {"vacation"}),
    ("top to go clubbing in", "top", {"party"}),
]
