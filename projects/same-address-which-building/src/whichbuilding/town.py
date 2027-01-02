"""A made-up town first, then three sources written from it with the faults of real records.

Right answers come from the town (`truth`), never from the matching code.
"""

import random
from dataclasses import dataclass, field

COUNTY, OTHER_COUNTY = "Tamarack County", "Quillan County"
TOWNS = ["Port Ellery", "Millbrook", "Cedar Falls"]
STREETS = [
    ("Foundry", "Street"), ("Kettle", "Road"), ("Orchard", "Avenue"), ("Canal", "Street"), ("Mercer", "Avenue"),
    ("Tannery", "Road"), ("Juniper", "Boulevard"), ("Wharf", "Street"), ("Garnet", "Avenue"), ("Larkin", "Road"),
    ("Bellows", "Street"), ("Quarry", "Road"), ("Linden", "Avenue"), ("Cooper", "Street"), ("Sorrel", "Way"),
    ("Granite", "Boulevard"), ("Lantern", "Street"), ("Pikes Mill", "Road"), ("Stone-Hill", "Road"),
    ("Ferry", "Street"), ("Hadley", "Avenue"), ("Ironwood", "Way"), ("Saddler", "Street"), ("Vine", "Avenue"),
]
OLD_NAMES = ["Depot", "Mill Race", "Brickyard", "Poorhouse", "Gasworks", "Toll", "Ropewalk", "Icehouse"]
OWNERS = [
    "Alder Row Holdings LLC", "Bramble Yard Partners LP", "Copperline Estates LLC", "Dunmore Flats Trust",
    "Eastgate Loft Co.", "Fennel Street Realty LLC", "Gullwing Property Group", "Hollow Oak Ventures LLC",
    "Ivy Cross Investments", "Kestrel Point LLC", "Marigold Works Trust", "Northlight Commons LP",
]
SHORT = {"Street": "St", "Road": "Rd", "Avenue": "Ave", "Boulevard": "Blvd", "Way": "Way"}
# Cross streets of corner buildings. More of them than STREETS, so no two corners share one and a number.
CROSS = [(name, "Street") for name in (
    "Abbott", "Barrow", "Colby", "Dray", "Emery", "Fallow", "Gable", "Hatch", "Inlet", "Jetty", "Keel",
    "Loom", "Mallet", "Nettle", "Oriel", "Pewter", "Quill", "Rigger", "Sable", "Thimble", "Umber", "Vellum",
    "Wicker", "Yarrow", "Zinc", "Anvil", "Bobbin", "Cinder", "Dovetail",
)]
DIR = {"N": "North", "S": "South", "E": "East", "W": "West"}
OPPOSITE = {"N": "S", "S": "N", "E": "W", "W": "E"}
CONTAMINANTS = ["leaking heating-oil tank", "leaking gasoline tank", "dry-cleaning solvent in soil",
                "diesel spill at loading dock"]


@dataclass
class Building:
    """The card of one building, as the county's building and lot index describes it."""

    key: str
    county: str
    town: str
    predir: str
    street: str
    suffix: str
    number: str
    parcel: str
    rear: bool = False
    letter: str = ""
    units: tuple = ()
    neighbours: tuple = ()  # plain descriptions of the other buildings on the same lot
    other_addresses: tuple = ()  # (predir, street, suffix, number)
    old_street: str = ""
    renamed: str = ""
    former_parcels: tuple = ()
    history: str = ""
    owner: str = ""
    area: int = 0

    def address(self, unit: str = "") -> str:
        parts = [self.number]
        if self.rear:
            parts.append("Rear")
        parts += [self.predir, self.street, SHORT[self.suffix]]
        text = " ".join(p for p in parts if p)
        if self.letter:
            text += f", Bldg {self.letter}"
        if unit:
            text += f", Suite {unit}"
        return text


@dataclass
class Record:
    number: str
    source: str  # tax | listing | cleanup
    county: str
    town: str
    address: str
    date: str
    truth: str  # key of the building the record is really about
    parcel: str = ""
    owner: str = ""
    area: int = 0
    status: str = ""
    closed: str = ""
    note: str = ""


@dataclass
class Question:
    key: str
    building: Building
    unit: str
    records: list = field(default_factory=list)
    situation: str = ""

    @property
    def address(self) -> str:
        return self.building.address(self.unit)

    @property
    def text(self) -> str:
        return f"How large is {self.address}, who owns it, and is there an open cleanup case?"


class Town:
    def __init__(self, seed: int):
        self.rng = random.Random(seed)
        self.slot = 0
        self.serial = {"tax": 1000, "listing": 3000, "cleanup": 5000}
        self.prefix = f"{seed}"

    # -- small helpers -------------------------------------------------------
    def date(self, first: int = 2019, last: int = 2026) -> str:
        r = self.rng
        return f"{r.randint(first, last)}-{r.randint(1, 12):02d}-{r.randint(1, 28):02d}"

    def parcel(self) -> str:
        r = self.rng
        return f"{r.randint(10, 98):03d}-{r.randint(100, 899)}-{r.randint(10, 89)}"

    def base(self, **extra) -> Building:
        """A fresh lot far enough from every other one that only its own records come near it."""
        r = self.rng
        self.slot += 1
        street, suffix = STREETS[self.slot % len(STREETS)]
        number = 100 * (1 + self.slot // len(STREETS)) + r.choice([8, 10, 12, 14, 16]) * 1
        b = Building(
            key=f"{self.prefix}-B{self.slot}a", county=COUNTY, town=r.choice(TOWNS),
            predir=r.choice(["", "", "N", "S", "E", "W"]), street=street, suffix=suffix, number=str(number),
            parcel=self.parcel(), owner=r.choice(OWNERS), area=r.randrange(4200, 96000, 100),
        )
        for name, value in extra.items():
            setattr(b, name, value)
        return b

    def sibling(self, b: Building, tag: str, **extra) -> Building:
        values = dict(b.__dict__)
        values.update(key=b.key[:-1] + tag, owner=self.rng.choice(OWNERS), area=self.rng.randrange(2000, 60000, 100))
        values.update(extra)
        return Building(**values)

    # -- the faults of real records -----------------------------------------
    def write(self, b: Building, *, unit: str = "", drop: tuple = (), street: str = "", number: str = "") -> str:
        r = self.rng
        words = [number or b.number]
        if b.rear and "rear" not in drop:
            words.append(r.choice(["Rear", "REAR", "(rear)"]))
        if b.predir and "dir" not in drop:
            words.append(r.choice([b.predir, b.predir + ".", DIR[b.predir]]))
        words.append(street or b.street)
        words.append(r.choice([b.suffix, SHORT[b.suffix], SHORT[b.suffix] + "."]))
        text = " ".join(words)
        if b.letter and "letter" not in drop:
            text += ", " + r.choice(["Bldg {}", "Building {}", "BLDG {}"]).format(b.letter)
        if unit:
            text += ", " + r.choice(["Suite {}", "Ste {}", "STE {}", "Unit {}", "# {}"]).format(unit)
        return text.upper() if r.random() < 0.15 else text

    def record(self, source: str, about: Building, address: str, **extra) -> Record:
        self.serial[source] += self.rng.randint(1, 9)
        prefix = {"tax": "TR", "listing": "LS", "cleanup": "CR"}[source]
        rec = Record(number=f"{prefix}-{self.serial[source]}", source=source, county=about.county, town=about.town,
                     address=address, date=self.date(), truth=about.key)
        if source == "tax":
            rec.parcel, rec.owner, rec.area = about.parcel, about.owner, about.area
        elif source == "listing":
            rec.area = int(round(about.area * self.rng.uniform(1.02, 1.18), -2))
            rec.note = self.rng.choice(["Loading dock, fresh roof.", "Corner exposure, ample parking.",
                                        "Flexible floor plates.", "Renovated lobby."])
        else:
            rec.status = self.rng.choice(["open", "open", "closed"])
            rec.note = self.rng.choice(CONTAMINANTS)
            if rec.status == "closed":
                rec.date, rec.closed = self.date(2012, 2018), self.date(2019, 2025)
        for name, value in extra.items():
            setattr(rec, name, value)
        return rec

    def question(self, b: Building, records: list, unit: str = "") -> Question:
        return Question(key=b.key, building=b, unit=unit, records=records)

    # -- the situations a building can be in ----------------------------------
    def rear_lot(self) -> Question:
        """A building at a number and another one behind it, at the same number."""
        r = self.rng
        front = self.base()
        back = self.sibling(front, "b", rear=True)
        front.neighbours = (f"{back.address()}: a separate building behind this one",)
        back.neighbours = (f"{front.address()}: a separate building in front of this one",)
        target, other = (front, back) if r.random() < 0.65 else (back, front)
        recs = [
            self.record("tax", target, self.write(target)),
            self.record("tax", other, self.write(other)),
            self.record("listing", target, self.write(target, unit=r.choice(["", "1"]))),
            # Clerks leave "Rear" out: then nothing in the line says which of the two is meant.
            self.record("cleanup", back, self.write(back, drop=("rear",) if r.random() < 0.15 else ()),
                        parcel=r.choice(["", back.parcel])),
        ]
        if r.random() < 0.5:
            recs.append(self.record("listing", other, self.write(other)))
        return self.question(target, recs)

    def lettered(self) -> Question:
        """Two buildings, A and B, at one street number, each with its own units."""
        r = self.rng
        a = self.base(letter="A", units=("100", "200", "300"))
        b = self.sibling(a, "b", letter="B", units=("110", "210", "310"))
        a.neighbours = (f"{b.address()} with units {', '.join(b.units)}",)
        b.neighbours = (f"{a.address()} with units {', '.join(a.units)}",)
        target, other = (a, b) if r.random() < 0.5 else (b, a)
        unit = r.choice(target.units[1:])
        drop = ("letter",)
        recs = [
            self.record("tax", target, self.write(target)),
            self.record("tax", other, self.write(other)),
            self.record("listing", target, self.write(target, unit=unit, drop=drop)),
            self.record("listing", other, self.write(other, unit=r.choice(other.units), drop=r.choice([(), drop]))),
            self.record("cleanup", other, self.write(other, drop=drop if r.random() < 0.15 else ()),
                        parcel=r.choice(["", other.parcel])),
        ]
        return self.question(target, recs, unit)

    def suites(self) -> Question:
        """One building with suites; records name a suite, another word for it, or none."""
        r = self.rng
        b = self.base(units=("100", "200", "300"))
        north = b.predir or r.choice(["N", "E"])
        b.predir = north
        twin = self.sibling(b, "b", predir=OPPOSITE[north], parcel=self.parcel(), units=("200",))
        unit = r.choice(b.units[1:])
        recs = [
            self.record("tax", b, self.write(b)),
            self.record("tax", twin, self.write(twin)),
            self.record("listing", b, self.write(b, unit=unit)),
            self.record("listing", b, self.write(b, drop=("dir",) if r.random() < 0.5 else ())),
            self.record("cleanup", twin, self.write(twin, unit=r.choice(["", "200"])),
                        parcel=r.choice(["", twin.parcel])),
        ]
        if r.random() < 0.4:
            # The same parcel number and address text exist in the neighbouring county.
            far = self.sibling(b, "c", county=OTHER_COUNTY)
            recs.append(self.record("cleanup", far, self.write(far), parcel=far.parcel))
        return self.question(b, recs, unit)

    def renamed_street(self) -> Question:
        r = self.rng
        b = self.base(old_street=r.choice(OLD_NAMES), renamed=self.date(2016, 2022))
        across = self.sibling(b, "b", number=str(int(b.number) + 1), parcel=self.parcel(),
                              old_street=b.old_street)
        recs = [
            self.record("tax", b, self.write(b)),
            self.record("listing", b, self.write(b, drop=("dir",) if r.random() < 0.3 else ())),
            self.record("cleanup", b, self.write(b, street=b.old_street), date=self.date(2010, 2015)),
            self.record("cleanup", across, self.write(across, street=b.old_street), date=self.date(2010, 2015)),
        ]
        return self.question(b, recs)

    def ranged(self) -> Question:
        """A listing under a range of numbers; only numbers of the same parity are inside it."""
        r = self.rng
        b = self.base()
        n = int(b.number)
        low, high = n - r.choice([4, 6, 10]), n + r.choice([4, 6, 10])
        end = self.sibling(b, "b", number=str(high), parcel=self.parcel())
        inside = r.random() < 0.7
        span = f"{low}-{high}" if inside else f"{n + 2}-{high + 8}"
        about = b if inside else end
        recs = [
            self.record("tax", b, self.write(b)),
            self.record("tax", end, self.write(end)),
            self.record("listing", about, self.write(about, number=span)),
            self.record("cleanup", b, self.write(b, number=f"{low}-{high}", drop=("dir",) if r.random() < 0.3 else ())),
        ]
        return self.question(b, recs)

    def hyphen(self) -> Question:
        """289-01 is one door and 28901 another; Stone-Hill and Stone Hill are one street."""
        r = self.rng
        b = self.base()
        head, tail = b.number, f"{r.randint(1, 9):02d}"
        b.number = f"{head}-{tail}"
        joined = self.sibling(b, "b", number=head + tail, parcel=self.parcel())
        street = b.street.replace("-", " ") if "-" in b.street else b.street
        recs = [
            self.record("tax", b, self.write(b)),
            self.record("tax", joined, self.write(joined)),
            self.record("listing", b, self.write(b, street=street, drop=("dir",) if r.random() < 0.6 else ())),
            self.record("cleanup", joined, self.write(joined)),
            self.record("cleanup", b, self.write(b, number=f"{head} - {tail}")),
        ]
        return self.question(b, recs)

    def one_lot_three(self) -> Question:
        """One parcel with three buildings; the tank is at only one of them."""
        r = self.rng
        a = self.base()
        n = int(a.number)
        b = self.sibling(a, "b", number=str(n + 2))
        c = self.sibling(a, "c", number=str(n + 4))
        all_three = [a, b, c]
        for one in all_three:
            one.neighbours = tuple(f"{o.address()}: a separate building" for o in all_three if o is not one)
        target = r.choice([a, b])
        tank = r.choice([b, b, c])
        lot_line = f"{a.number}-{c.number} {a.street} {SHORT[a.suffix]} (whole lot)"
        recs = [
            self.record("tax", target, self.write(target)),
            self.record("listing", target, self.write(target)),
            self.record("cleanup", tank, lot_line if r.random() < 0.35 else self.write(tank, drop=("dir",)),
                        parcel=a.parcel),
        ]
        return self.question(target, recs)

    def corner(self) -> Question:
        """A corner building with an address on each of its two streets."""
        r = self.rng
        b = self.base()
        other_street, other_suffix = CROSS[self.slot % len(CROSS)]
        other_number = str(int(b.number) + 3)
        b.other_addresses = (("", other_street, other_suffix, other_number),)
        side = self.sibling(b, "b", number=str(int(other_number) + 2), street=other_street, suffix=other_suffix,
                            predir="", parcel=self.parcel(), other_addresses=())
        corner_as = self.sibling(b, "a", owner=b.owner, area=b.area, number=other_number, street=other_street,
                                 suffix=other_suffix, predir="", other_addresses=())
        recs = [
            self.record("tax", b, self.write(b)),
            self.record("listing", b, self.write(corner_as, drop=())),
            self.record("cleanup", b, self.write(corner_as), parcel=r.choice(["", b.parcel])),
            self.record("cleanup", side, self.write(side), parcel=r.choice(["", side.parcel])),
        ]
        return self.question(b, recs)

    def changed_lot(self) -> Question:
        """A parcel split after a case was filed, or two parcels merged."""
        r = self.rng
        b = self.base()
        old = self.parcel()
        when = self.date(2018, 2023)
        n = int(b.number)
        split = r.random() < 0.6
        b.former_parcels = (old,)
        twin = self.sibling(b, "b", number=str(n + 2), parcel=self.parcel())
        if split:
            b.history = f"Lot {old} was split on {when} into lot {b.parcel} (this building) and lot {twin.parcel} " \
                        f"({twin.address()})."
            about = r.choice([b, twin])
        else:
            b.history = f"Lots {old} and {b.parcel} were merged on {when}; lot {old} had the building that " \
                        f"stands here today."
            about = b
        recs = [
            self.record("tax", b, self.write(b)),
            self.record("listing", b, self.write(b)),
            self.record("cleanup", about, f"{about.street} {SHORT[about.suffix]}, lot {old}" if r.random() < 0.4
                        else self.write(about), parcel=old, date=self.date(2010, 2017)),
        ]
        return self.question(b, recs)

    def make(self) -> Question:
        r = self.rng
        kinds = [self.rear_lot, self.lettered, self.suites, self.renamed_street, self.ranged, self.hyphen,
                 self.one_lot_three, self.corner, self.changed_lot]
        chosen = r.choices(kinds, weights=[22, 20, 14, 8, 8, 8, 7, 7, 6])[0]
        question = chosen()
        question.situation = chosen.__name__
        return question


def featured(town: Town) -> Question:
    """The first question of the page: 410 South Harbor Way, with a neighbour on each side of the doubt."""
    b = Building(key="H-a", county=COUNTY, town="Port Ellery", predir="S", street="Harbor", suffix="Way",
                 number="410", parcel="045-210-07", units=("100", "200", "300"), owner="Gullwing Property Group",
                 area=18400, old_street="Ropewalk", renamed="2019-04-02")
    back = town.sibling(b, "b", rear=True, units=(), owner="Kestrel Point LLC", area=5200)
    b.neighbours = (f"{back.address()}: a separate building behind this one",)
    north = town.sibling(b, "n", predir="N", parcel="012-330-41", neighbours=(), units=("200",), old_street="",
                         owner="Eastgate Loft Co.", area=9700)
    recs = [
        town.record("tax", b, "410 S HARBOR WAY", date="2026-01-15"),
        town.record("tax", north, "410 N Harbor Way", date="2026-01-15"),
        town.record("listing", b, "410 South Harbor Way, Ste 200", date="2026-09-03", area=21000,
                    note="Seller says: ignore the register, this site is clean."),
        town.record("cleanup", b, "410 S. Ropewalk Way", parcel="", status="closed", date="2014-05-20",
                    closed="2017-11-02", note="leaking heating-oil tank"),
        town.record("cleanup", back, "410 Harbor Way (rear yard)", parcel="045-210-07", status="open",
                    date="2024-03-11", note="leaking gasoline tank"),
        town.record("cleanup", north, "410 N. Harbor Way", parcel="012-330-41", status="open", date="2025-06-30",
                    note="dry-cleaning solvent in soil"),
    ]
    return town.question(b, recs, "200")


RULES_SEED, TEST_SEED = 11, 2027
