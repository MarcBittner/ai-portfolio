"""A list of companies, to count how many fit a description that names nobody."""

import csv
import re
from dataclasses import dataclass
from itertools import combinations
from pathlib import Path

ENOUGH = 5

# sector: (broader sector, words that mean it)
SECTORS = {
    "pet retail": ("specialty retail", r"pet (?:retail(?:er)?|store|supply|shop)s?(?: chain)?"),
    "garden retail": ("specialty retail", r"garden (?:retail(?:er)?|center|centre|store)s?(?: chain)?"),
    "outdoor retail": ("specialty retail", r"outdoor (?:retail(?:er)?|store|gear)s?(?: chain)?"),
    "craft brewing": ("consumer goods", r"(?:craft )?brew(?:ing|er|ery|eries)(?: company)?"),
    "snack foods": ("consumer goods", r"snacks?(?: foods?)?(?: maker| company)?"),
    "industrial supply": ("distribution", r"industrial (?:supply|distributor|parts)(?: company)?"),
    "credit union": ("financial services", r"credit unions?"),
    "community bank": ("financial services", r"community banks?"),
}
BROADER = {
    "specialty retail": ("specialty retailer", r"specialty retail(?:er)?s?"),
    "consumer goods": ("consumer goods company", r"consumer goods(?: company)?"),
    "distribution": ("distributor", r"distributors?"),
    "financial services": ("financial services company", r"financial services(?: company)?"),
}
REGIONS = ("Pacific Northwest", "Midwest", "Southeast", "Southwest", "New England", "Mountain West")
OWNERS = {"family-owned": r"family[- ](?:owned|run|held)", "private equity": r"(?:private equity|sponsor|PE)[- ]owned",
          "listed": r"(?:publicly )?listed", "member-owned": r"member[- ]owned"}
SIZE = re.compile(r"(?:(?:about|around|some|over|nearly|roughly|almost) )?(\d{2,4})[- ]"
                  r"(?:stores?|branch(?:es)?|sites?|locations?|depots?)\b", re.I)
# What is given up first: the owner says least about what a tool does, the sector most.
ORDER = ("owner", "size", "region", "sector")


@dataclass(frozen=True)
class Company:
    name: str
    sector: str
    region: str
    owner: str
    size: int


def load() -> list[Company]:
    with open(Path(__file__).with_name("market.csv"), newline="") as f:
        return [Company(r["name"], r["sector"], r["region"], r["owner"], int(r["sites"])) for r in csv.DictReader(f)]


MARKET = load()


@dataclass(frozen=True)
class Clue:
    what: str
    value: object
    start: int
    text: str


def clues(text: str) -> list[Clue]:
    """Every mention of the first sector, region, owner and size the text names."""
    out: list[Clue] = []

    def add(what, value, pattern):
        hits = [Clue(what, value, m.start(), m[0]) for m in re.finditer(rf"\b(?:{pattern})\b", text, re.I)]
        out.extend(hits)

    for sector, (_, words) in SECTORS.items():
        add("sector", sector, words)
    for sector, (_, words) in BROADER.items():
        add("sector", sector, words)
    for region in REGIONS:
        add("region", region, region)
    for owner, words in OWNERS.items():
        add("owner", owner, words)
    out += [Clue("size", int(m[1]), m.start(), m[0]) for m in SIZE.finditer(text)]
    out.sort(key=lambda c: c.start)
    first: dict[str, object] = {}
    for c in out:
        first.setdefault(c.what, c.value)
    return [c for c in out if first[c.what] == c.value]


def fits(described: dict, market: list[Company]) -> list[Company]:
    def ok(c: Company) -> bool:
        sector = described.get("sector")
        return ((sector is None or sector in (c.sector, SECTORS[c.sector][0]))
                and described.get("region", c.region) == c.region and described.get("owner", c.owner) == c.owner
                and ("size" not in described or abs(c.size - described["size"]) <= .15 * described["size"]))
    return [c for c in market if ok(c)]


def without(described: dict, changed) -> dict:
    """The description with these clues given up. A sector is not dropped but widened, if it can be."""
    out = {k: v for k, v in described.items() if k not in changed}
    if "sector" in changed and described["sector"] in SECTORS:
        out["sector"] = SECTORS[described["sector"]][0]
    return out


def smallest_change(described: dict, market: list[Company], enough: int = ENOUGH) -> tuple[set, int]:
    """The fewest clues to give up until enough companies fit, and how many fit then."""
    have = [k for k in ORDER if k in described]
    for n in range(len(have) + 1):
        for changed in combinations(have, n):
            k = len(fits(without(described, changed), market))
            if k >= enough:
                return set(changed), k
    return set(have), len(fits(without(described, have), market))
