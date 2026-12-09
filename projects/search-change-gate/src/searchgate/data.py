"""Seeded synthetic parts catalog with graded relevance labels.

Labels follow from how each product and query was generated, never from a ranker's output.
"""

from __future__ import annotations

import random
from dataclasses import dataclass

# category: (title noun, shopper phrasing, description words)
CATEGORIES = {
    "fan": ("cooling fan", "blower", "airflow thermal chassis ventilation"),
    "psu": ("power supply", "power brick", "watt redundant voltage rail"),
    "ssd": ("solid state drive", "flash disk", "nvme storage endurance capacity"),
    "nic": ("network adapter", "ethernet card", "port bandwidth offload fiber"),
    "ram": ("memory module", "ram stick", "dimm ecc registered speed"),
    "cable": ("patch cable", "network cord", "shielded connector length rack"),
    "ups": ("battery backup", "uninterruptible supply", "runtime surge outage protection"),
    "rail": ("mounting rail", "slide kit", "rack shelf bracket install"),
}
BRANDS = ["Norvik", "Cobalt", "Heliox", "Quanta Ridge", "Ostler"]
GRADES = ["compact", "quiet", "high density", "industrial"]


@dataclass(frozen=True)
class Product:
    id: str
    sku: str
    category: str
    brand: str
    grade: str
    title: str
    description: str


@dataclass(frozen=True)
class Query:
    id: str
    cls: str
    text: str
    rels: dict[str, int]


def catalog(seed: int = 7) -> list[Product]:
    rng = random.Random(seed)
    out: list[Product] = []
    for cat, (noun, alt, words) in CATEGORIES.items():
        for brand in BRANDS:
            for i, grade in enumerate(GRADES):
                sku = f"{cat[:2].upper()}{BRANDS.index(brand) + 1}-{rng.randint(1000, 9999)}-{'ABCD'[i]}"
                pick = rng.sample(words.split(), 3)
                desc = f"{grade} {noun} for servers and racks. {' '.join(pick)}."
                if rng.random() < 0.35:
                    desc += f" Some buyers call it a {alt}."
                # accessories mention other parts' numbers: the trap for tokenizers that split them
                if out and rng.random() < 0.3:
                    desc += f" Replaces or pairs with {rng.choice(out).sku}."
                out.append(Product(f"p{len(out):03d}", sku, cat, brand, grade,
                                   f"{brand} {grade} {noun}", desc))
    return out


def queries(products: list[Product], seed: int = 11) -> list[Query]:
    rng = random.Random(seed)
    out: list[Query] = []

    def add(cls: str, text: str, rels: dict[str, int]) -> None:
        out.append(Query(f"q{len(out) + 1:02d}", cls, text, rels))

    def graded(cat: str, brand: str | None = None, grade: str | None = None) -> dict[str, int]:
        rels = {}
        for p in products:
            if p.category != cat:
                continue
            miss = (brand is not None and p.brand != brand) + (grade is not None and p.grade != grade)
            rels[p.id] = 3 - 2 * miss if miss < 2 else 0
        return {k: v for k, v in rels.items() if v}

    for p in rng.sample(products, 12):
        add("part_number", p.sku, {p.id: 3})
    for cat, (noun, _alt, _w) in CATEGORIES.items():
        b = rng.choice(BRANDS)
        add("head", f"{b} {noun}", graded(cat, brand=b))
    for cat, (_noun, alt, _w) in CATEGORIES.items():
        g = rng.choice(GRADES)
        add("shopper_words", f"{g} {alt}", graded(cat, grade=g))
    for cat, (noun, _alt, _w) in CATEGORIES.items():
        b = rng.choice(BRANDS)
        word = max(noun.split(), key=len)
        i = rng.randrange(1, len(word) - 2)
        typo = word[:i] + word[i + 1] + word[i] + word[i + 2:]
        add("misspelled", f"{b} {noun.replace(word, typo)}", graded(cat, brand=b))
    return out
