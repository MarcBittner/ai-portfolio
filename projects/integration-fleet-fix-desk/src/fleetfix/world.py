"""Invented clients, sources and files. A fixed seed gives every start the same night."""

import random
from dataclasses import dataclass, field
from datetime import date

from .config import FIELDS
from .engine import File, Row

NIGHT = "2026-12-22"
EVENING_BEFORE = "2026-12-21"
LAST_GOOD = "2026-12-20"

PLATFORM = {
    "format": "csv",
    "delimiter": ",",
    "mode": "full",
    "date_format": "YYYY-MM-DD",
    "columns": {f: f.upper() for f in FIELDS},
    "tiers": {"EE": "employee_only", "ES": "employee_spouse", "EC": "employee_children", "FAM": "family"},
    "checks": {"trailer_count": True, "max_missing_share": 0.2, "max_moved_share": 0.2},
}
FAMILIES = {
    "pellan-export": ("Pellan carrier export", {
        "date_format": "MM/DD/YYYY",
        "columns": {"member_id": "MBR_ID", "plan": "PLAN_CD", "tier": "COV_LVL", "effective_date": "EFF_DT",
                    "end_date": "TERM_DT", "premium": "PREM_AMT"},
    }),
    "paylane-export": ("Paylane payroll export", {
        "delimiter": "|",
        "mode": "changes",
        "columns": {"member_id": "EMP_NO", "plan": "DED_CODE", "tier": "COV_TIER", "effective_date": "START",
                    "end_date": "STOP", "premium": "AMOUNT"},
        "tiers": {"1": "employee_only", "2": "employee_spouse", "3": "employee_children", "4": "family"},
    }),
    "tessaly-export": ("Tessaly broker export", {
        "delimiter": ";",
        "columns": {"member_id": "MemberRef", "plan": "Plan", "tier": "Tier", "effective_date": "From",
                    "end_date": "To", "premium": "Premium"},
        "tiers": {"SGL": "employee_only", "2P": "employee_spouse", "PC": "employee_children", "FM": "family"},
    }),
    "granite-fixed": ("Granite fixed-width export", {
        "format": "fixed",
        "date_format": "YYYYMMDD",
        "positions": {"member_id": [0, 8], "plan": [8, 16], "tier": [16, 19], "effective_date": [19, 27],
                      "end_date": [27, 35], "premium": [35, 44]},
    }),
}
# id: (name, export system, number of clients, own settings)
SOURCES = {
    "harborline-dental": ("Harborline Dental", "pellan-export", 118, {}),
    "brightwater-dental": ("Brightwater Dental", "pellan-export", 204, {}),
    "oakmere-life": ("Oakmere Life", "pellan-export", 187, {"columns": {"plan": "PRODUCT_CD"}}),
    "stonefield-disability": ("Stonefield Disability", "pellan-export", 96, {}),
    "paylane-weekly": ("Paylane Weekly", "paylane-export", 34, {}),
    "paylane-biweekly": ("Paylane Biweekly", "paylane-export", 61, {}),
    "paylane-monthly": ("Paylane Monthly", "paylane-export", 23, {"date_format": "MM/DD/YYYY"}),
    "cascadia-vision": ("Cascadia Vision", "tessaly-export", 162, {}),
    "lumen-vision": ("Lumen Vision", "tessaly-export", 149, {"date_format": "DD-MM-YYYY"}),
    "alderway-health": ("Alderway Health", "tessaly-export", 233, {}),
    "northmoor-health": ("Northmoor Health", "granite-fixed", 251, {}),
    "quillfeather-hsa": ("Quillfeather HSA", "granite-fixed", 126, {"date_format": "YYYYMMDD"}),
    "tamarack-accident": ("Tamarack Accident", "granite-fixed", 88, {}),
    "corvane-hris": ("Corvane HRIS", "", 278, {}),
    "merriwick-hris": ("Merriwick HRIS", "", 253, {"delimiter": "|"}),
    "dunmore-hris": ("Dunmore HRIS", "", 137, {"columns": {"member_id": "WORKER_ID"}}),
}
FAMILIES["direct"] = ("Direct HRIS files", {})
for _id, (_n, _f, _c, _p) in list(SOURCES.items()):
    SOURCES[_id] = (_n, _f or "direct", _c, _p)

FIRST = ["Alder", "Birch", "Cedar", "Dover", "Ember", "Fallow", "Garnet", "Hollis", "Ivory", "Juniper", "Kestrel", "Larkspur", "Marlow", "Nettle", "Orchard", "Pewter", "Quarry", "Rowan", "Sable", "Thistle"]
SECOND = ["Foods", "Freight", "Tools", "Clinics", "Paper", "Motors", "Schools", "Textiles", "Farms", "Stores", "Glass", "Hotels", "Energy", "Print", "Bakery", "Marine", "Steel", "Books", "Labs", "Homes"]
CLIENTS = [f"{a} {b}" for a in FIRST for b in SECOND]
PLANS = ("BASIC", "CORE", "PLUS")
BASE_PREMIUM = {"employee_only": 2140, "employee_spouse": 4275, "employee_children": 4890, "family": 6920}


@dataclass
class Integration:
    id: str
    client: str
    source: str
    family: str
    override: dict
    files: list[File]
    known: dict[str, Row]
    as_of: dict[str, str]
    hand_loaded: int = 0


@dataclass
class World:
    integrations: dict[str, Integration] = field(default_factory=dict)


def show_date(iso: str | None, fmt: str) -> str:
    if not iso:
        return ""
    y, m, d = iso.split("-")
    return fmt.replace("YYYY", y).replace("MM", m).replace("DD", d)


def render(cfg: dict, rows: dict[str, Row], *, date_format=None, tier_header=None, codes=None, promised=None) -> str:
    fmt = date_format or cfg["date_format"]
    code = {v: k for k, v in cfg["tiers"].items()}
    names = [cfg["columns"][f] for f in FIELDS]
    if tier_header:
        names[FIELDS.index("tier")] = tier_header
    table = [
        [m, r.plan, (codes or {}).get(m, code[r.tier]), show_date(r.effective_date, fmt), show_date(r.end_date, fmt),
         f"{r.premium // 100}.{r.premium % 100:02d}"]
        for m, r in rows.items()
    ]
    count = promised or len(rows)
    if cfg["format"] == "fixed":
        spans = [cfg["positions"][f] for f in FIELDS]
        lines = ["".join(v.ljust(b - a) for v, (a, b) in zip(cells, spans, strict=True)).rstrip() for cells in table]
        return "\n".join([*lines, f"TRL{count}"]) + "\n"
    sep = cfg["delimiter"]
    return "\n".join(sep.join(cells) for cells in [names, *table, ["TRL", str(count)]]) + "\n"


def start_date(rng: random.Random) -> str:
    """Cover usually starts on the first of a month. A few people join mid-month."""
    year, month = rng.choice((2024, 2025, 2026)), rng.randint(1, 12)
    day = rng.randint(2, 28) if rng.random() < 0.08 else 1
    return date(year, month, day).isoformat()


def person(rng: random.Random) -> Row:
    tier = rng.choices(tuple(BASE_PREMIUM), (5, 2, 1, 3))[0]
    plan = rng.choice(PLANS)
    return Row(plan, tier, start_date(rng), None, BASE_PREMIUM[tier] + 650 * PLANS.index(plan))


def build(resolve) -> World:
    """`resolve(source, override)` gives the full configuration of one integration."""
    rng = random.Random(20261222)
    world = World()
    for source, (_, family, count, _) in SOURCES.items():
        clients = sorted(rng.sample(range(len(CLIENTS)), count))
        cfg = resolve(source, {})
        for n, c in enumerate(clients):
            base = 10_000 + c * 50
            known = {f"M{base + i}": person(rng) for i in range(rng.randint(8, 14))}
            tonight = dict(known)
            if rng.random() < 0.3:
                m = rng.choice(list(tonight))
                tonight[m] = Row(**{**vars(tonight[m]), "plan": rng.choice(PLANS)})
            if rng.random() < 0.3:
                tonight[f"M{base + 40}"] = person(rng)
            if rng.random() < 0.2:
                tonight.pop(next(iter(tonight)))
            integration = Integration(
                f"{source}/{CLIENTS[c].lower().replace(' ', '-')}", CLIENTS[c], source, family, {}, [], known,
                dict.fromkeys(known, LAST_GOOD),
            )
            tell_story(rng, integration, cfg, tonight, n)
            world.integrations[integration.id] = integration
    return world


def with_start(row: Row, iso: str) -> Row:
    return Row(**{**vars(row), "effective_date": iso})


def tell_story(rng, it: Integration, cfg: dict, tonight: dict[str, Row], n: int) -> None:
    def put(text, day=NIGHT):
        it.files.append(File(f"{it.source}_{it.client.lower().replace(' ', '-')}_{day.replace('-', '')}.txt", day, text))

    if it.source == "harborline-dental":
        # The carrier moved to day-first dates on this night, except for clients still on its old portal.
        old_portal = n % 17 == 3
        quiet, nearly_quiet = n % 24 == 5, n % 29 == 8
        if quiet or nearly_quiet:
            year = {m: tonight[m].effective_date[:4] for m in tonight}
            tonight = {m: with_start(r, f"{year[m]}-01-01") for m, r in tonight.items()}
            if nearly_quiet:
                moved = next(m for m in tonight if m in it.known)
                tonight[moved] = with_start(tonight[moved], f"{year[moved]}-0{rng.randint(3, 9)}-01")
            it.known = {m: with_start(r, tonight[m].effective_date) if m in tonight else r for m, r in it.known.items()}
        elif not old_portal and n % 30 == 2:
            # Left over from an earlier hurried fix: it says what the export system says, and hides later edits.
            it.override = {"date_format": "MM/DD/YYYY"}
        put(render(cfg, tonight, date_format="MM/DD/YYYY" if old_portal else "DD/MM/YYYY"))
    elif it.family == "paylane-export":
        # The export renamed one column two nights ago. Clients on the older version still send the old name.
        members = list(tonight)
        for i, day in enumerate((EVENING_BEFORE, NIGHT)):
            part = {}
            for m in members[i :: 2][:5] + members[:1]:
                row = tonight[m]
                plan = PLANS[(PLANS.index(row.plan) + i + 1) % 3] if m == members[0] else row.plan
                part[m] = Row(**{**vars(row), "plan": plan})
            put(render(cfg, part, tier_header=None if n % 6 == 4 else "TIER_LEVEL"), day)
            if i == 1 and n % 20 == 7:
                # Someone already typed in the newest file by hand.
                it.known = {**it.known, **part}
                it.as_of = {**it.as_of, **dict.fromkeys(part, day)}
                it.hand_loaded = len(part)
    elif it.source == "cascadia-vision" and n % 6 == 1:
        # A new code. Some people carrying it were on file as spouses, some are new.
        codes = {}
        for m in list(tonight)[1 : 3 + n % 2]:
            tonight[m] = Row(**{**vars(tonight[m]), "tier": "employee_spouse"})
            if m in it.known and n % 4 == 1:
                it.known[m] = Row(**{**vars(it.known[m]), "tier": "employee_spouse"})
            elif it.known.pop(m, None):
                it.as_of.pop(m)
            codes[m] = "DP"
        if n % 48 == 25:
            it.override = {"tiers": {"DP": "employee_partner"}}
        put(render(cfg, tonight, codes=codes))
    elif it.source == "northmoor-health" and n == 40:
        put(render(cfg, dict(list(tonight.items())[:4]), promised=len(tonight)))
    elif it.source == "corvane-hris" and n == 77:
        put(render(cfg, dict(list(tonight.items())[: len(tonight) // 2])))
    else:
        put(render(cfg, tonight))
