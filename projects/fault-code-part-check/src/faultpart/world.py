"""The made-up dealer: every machine, part number, page and stock figure is invented here."""

from dataclasses import dataclass, field
from datetime import date
from functools import cache

TODAY = date(2027, 1, 4)

MACHINE_TYPES = {"LD4": "compact loader", "EX7": "excavator", "GN2": "generator set", "CP3": "compactor"}

# range id: (machine type, first serial, last serial, number base of its parts, has hydraulics)
RANGES = {
    "LD4A": ("LD4", 1, 499, 1100, True),
    "LD4B": ("LD4", 500, 999, 4400, True),
    "EX7A": ("EX7", 1, 499, 2100, True),
    "EX7B": ("EX7", 500, 999, 2600, True),
    "GN2": ("GN2", 1, 999, 3100, False),
    "CP3": ("CP3", 1, 999, 5100, True),
}

FAILURES = {
    2: "data erratic, intermittent or incorrect",
    3: "voltage above normal, or shorted to high source",
    4: "voltage below normal, or shorted to low source",
    16: "data valid but above normal operating range",
    18: "data valid but below normal operating range",
}


@dataclass(frozen=True)
class Component:
    spn: int
    name: str
    controller: str
    offset: int
    measure: str
    actions: dict  # failure type -> "cable" | "sensor" | "connector" | "measure" | machine part


COMPONENTS = {
    c.spn: c
    for c in (
        Component(411, "engine oil pressure", "engine", 11, "Measure the oil pressure with a hand gauge",
                  {2: "connector", 3: "cable", 4: "sensor", 16: "measure", 18: "measure"}),
        Component(412, "charge air pressure", "engine", 71, "Measure the charge air pressure with a gauge",
                  {2: "connector", 3: "cable", 4: "sensor", 16: "measure", 18: "charge air hose"}),
        Component(413, "engine coolant temperature", "engine", 31, "Check the coolant level and the fan",
                  {2: "connector", 3: "cable", 4: "sensor", 16: "thermostat", 18: "measure"}),
        Component(414, "fuel pressure", "engine", 41, "Measure the fuel pressure at the test port",
                  {2: "connector", 3: "cable", 4: "sensor", 16: "measure", 18: "fuel filter"}),
        Component(621, "main pump pressure", "hydraulic", 51, "Measure the main pump pressure at the test port",
                  {2: "connector", 3: "cable", 4: "sensor", 16: "measure", 18: "measure"}),
        Component(622, "hydraulic oil temperature", "hydraulic", 61, "Clean the oil cooler and measure again",
                  {2: "connector", 3: "cable", 4: "sensor", 16: "measure", 18: "measure"}),
        Component(623, "pilot pressure", "hydraulic", 81, "Measure the pilot pressure at the test port",
                  {2: "connector", 3: "cable", 4: "cable", 16: "measure", 18: "pilot filter"}),
    )
}

PREFIX = {"cable": "K", "sensor": "S", "connector": "C", "charge air hose": "H", "thermostat": "T",
          "fuel filter": "F", "pilot filter": "F"}

# number printed in the manual -> number that replaced it
REPLACED = {"S-1111": "S-1119", "K-2171": "K-2178", "F-3141": "F-3149", "C-5151": "C-5158"}


@dataclass(frozen=True)
class Sentence:
    text: str
    failures: tuple = ()  # the failure types this sentence is about; empty: none in particular


@dataclass(frozen=True)
class Page:
    page_id: str
    machine_type: str
    serial_from: int
    serial_to: int
    controller: str
    spn: int
    title: str
    body: tuple
    replaces: str = ""  # a bulletin replaces this manual page
    withdraws: tuple = ()  # part numbers a bulletin says not to fit
    open: bool = True

    @property
    def sentences(self):
        return [s.text for s in self.body]


@dataclass(frozen=True)
class Machine:
    serial: str
    machine_type: str
    number: int
    delivered: date
    hours: int


@dataclass(frozen=True)
class Part:
    number: str
    name: str
    fits: tuple  # ((machine type, first serial, last serial), ...)


@dataclass
class World:
    machines: dict = field(default_factory=dict)
    pages: list = field(default_factory=list)
    bulletins: list = field(default_factory=list)
    parts: dict = field(default_factory=dict)
    replaced: dict = field(default_factory=lambda: dict(REPLACED))
    stock: dict = field(default_factory=dict)
    other_stock: dict = field(default_factory=dict)
    orders: dict = field(default_factory=dict)
    truck: dict = field(default_factory=dict)
    history: dict = field(default_factory=dict)


def part_name(kind, component):
    if kind == "sensor":
        return f"{component.name} sensor"
    if kind in ("cable", "connector"):
        return f"{component.name} {'cable set' if kind == 'cable' else 'connector kit'}"
    return kind


def number_of(range_id, component, kind):
    return f"{PREFIX[kind]}-{RANGES[range_id][3] + component.offset}"


def _sentence(component, failure, kind, number):
    lead = f"With failure type {failure}"
    if kind == "measure":
        return f"{lead} the sensor is reading true: do not order a part. {component.measure} first."
    why = {
        "cable": "the signal line is open or touches battery voltage",
        "sensor": "the sensor has shorted inside",
        "connector": "the signal comes and goes at the plug",
        "charge air hose": "the sensor is reading true and the hose is leaking",
        "thermostat": "the sensor is reading true and the thermostat sticks shut",
        "fuel filter": "the sensor is reading true and the filter is blocked",
        "pilot filter": "the sensor is reading true and the filter is blocked",
    }[kind]
    if component.spn == 623 and failure == 4:
        why = "on this circuit the fault is almost always a chafed line, not the sensor"
    return f"{lead} {why}: replace {part_name(kind, component)} {number}."


NOTES = {
    414: ("When a charge air pressure code 412 with failure type 18 shows at the same time, it follows from "
          "low fuel pressure: deal with this page first and leave the charge air hose.", (18,)),
    621: ("A pilot pressure code 623 with failure type 18 that shows together with this one follows from the "
          "main pump: deal with this page first and leave the pilot filter.", (18,)),
}


def _manual_page(range_id, component):
    machine_type, first, last, _, _ = RANGES[range_id]
    body = [Sentence(f"This page covers the {component.name} circuit of the {MACHINE_TYPES[machine_type]} "
                     f"{machine_type}, serial numbers {first:04d} to {last:04d}.")]
    for failure, kind in component.actions.items():
        number = "" if kind == "measure" else number_of(range_id, component, kind)
        body.append(Sentence(_sentence(component, failure, kind, number), (failure,)))
    if component.spn in NOTES:
        body.append(Sentence(*NOTES[component.spn]))
    return Page(f"SM-{range_id}-{component.spn}", machine_type, first, last, component.controller,
                component.spn, f"Service manual {range_id}: {component.name}", tuple(body))


def _bulletin(number, range_id, spn, title, text, failure, replaces="", withdraws=(), is_open=True):
    machine_type, first, last, _, _ = RANGES[range_id]
    return Page(number, machine_type, first, last, COMPONENTS[spn].controller, spn,
                f"Service bulletin {number}: {title}", tuple(Sentence(t, (failure,)) for t in text),
                replaces, tuple(withdraws), is_open)


def _bulletins():
    return [
        _bulletin("B-27-01", "EX7B", 411, "oil pressure signal line", (
            "This bulletin replaces page SM-EX7B-411 for failure type 3.",
            "The cable set alone fails again within weeks: with failure type 3 do not fit cable set K-2611.",
            "With failure type 3 replace engine harness W-2611."), 3,
            replaces="SM-EX7B-411", withdraws=("K-2611",)),
        _bulletin("B-27-02", "LD4B", 414, "finer fuel filter", (
            "Filter F-4441 clogs early on this range.",
            "With failure type 18 replace fuel filter F-4449."), 18,
            replaces="SM-LD4B-414", withdraws=("F-4441",)),
        _bulletin("B-27-03", "CP3", 621, "pump connector", (
            "With failure type 2 do not fit connector kit C-5151 or C-5158.",
            "With failure type 2 take no part: tighten the ground strap at the pump first."), 2,
            replaces="SM-CP3-621", withdraws=("C-5151", "C-5158")),
        _bulletin("B-26-09", "GN2", 413, "coolant sensor, closed", (
            "With failure type 4 update the controller before any other work.",), 4, is_open=False),
    ]


# serial, delivered, hours
MACHINES = (
    ("LD4-0112", date(2022, 3, 14), 4210), ("LD4-0231", date(2023, 1, 9), 3180),
    ("LD4-0318", date(2023, 5, 2), 2660), ("LD4-0547", date(2024, 4, 22), 1730),
    ("LD4-0602", date(2025, 2, 3), 1105), ("LD4-0733", date(2025, 9, 15), 640),
    ("EX7-0045", date(2022, 7, 1), 5020), ("EX7-0188", date(2023, 3, 20), 3890),
    ("EX7-0512", date(2024, 8, 12), 1540), ("EX7-0640", date(2025, 6, 30), 910),
    ("GN2-0021", date(2023, 11, 6), 2210), ("GN2-0093", date(2025, 4, 28), 870),
    ("CP3-0107", date(2024, 2, 19), 1980), ("CP3-0255", date(2025, 10, 6), 430),
)

# serial -> (date, part number or "", what was done)
FITTED = {
    "LD4-0547": [(date(2026, 6, 11), "S-4471", "Charge air pressure sensor S-4471 fitted for code 412/4.")],
    "LD4-0602": [(date(2026, 12, 14), "C-4431", "Coolant temperature connector kit C-4431 fitted for code 413/2.")],
    "LD4-0733": [(date(2026, 12, 20), "S-4431", "Coolant temperature sensor S-4431 fitted for code 413/4.")],
    "CP3-0255": [(date(2026, 12, 10), "K-5171", "Charge air pressure cable set K-5171 fitted for code 412/3.")],
    "EX7-0188": [(date(2026, 11, 30), "C-2181", "Pilot pressure connector kit C-2181 fitted for code 623/2.")],
    "LD4-0231": [(date(2025, 3, 3), "S-1111", "Oil pressure sensor S-1111 fitted for code 411/4.")],
}

# branch stock that differs from two on the shelf
SHELF = {"K-4471": 0, "W-2611": 0, "S-4471": 0, "S-1111": 3, "S-1119": 1, "K-2178": 0, "F-3141": 2,
         "F-4449": 0, "H-3171": 0}


@cache
def build():
    w = World()
    for serial, delivered, hours in MACHINES:
        machine_type, number = serial.split("-")
        w.machines[serial] = Machine(serial, machine_type, int(number), delivered, hours)
        services = [(date(2026, 8, 3), "", "500 hour service: oils and filters changed.")]
        w.history[serial] = sorted(services + FITTED.get(serial, []), reverse=True)
    for range_id, (machine_type, first, last, _, hydraulics) in RANGES.items():
        for component in COMPONENTS.values():
            if component.controller == "hydraulic" and not hydraulics:
                continue
            w.pages.append(_manual_page(range_id, component))
            for kind in component.actions.values():
                if kind != "measure":
                    number = number_of(range_id, component, kind)
                    w.parts[number] = Part(number, part_name(kind, component), ((machine_type, first, last),))
    w.bulletins = _bulletins()
    w.parts["W-2611"] = Part("W-2611", "engine harness", (("EX7", 500, 999),))
    w.parts["F-4449"] = Part("F-4449", "fuel filter", (("LD4", 500, 999),))
    for old, new in w.replaced.items():
        w.parts[new] = Part(new, w.parts[old].name, w.parts[old].fits)
    for i, number in enumerate(sorted(w.parts)):
        w.stock[number] = (SHELF.get(number, 2), f"shelf {chr(65 + i % 6)}-{i % 17 + 1:02d}")
        if w.stock[number][0] == 0:
            w.other_stock[number] = {"north branch": 1}
            w.orders[number] = "2027-01-12"
    w.truck = {"C-4411": 1, "F-3149": 1}
    return w
