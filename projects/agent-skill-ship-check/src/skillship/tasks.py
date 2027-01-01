"""The 60 past tasks (made up): what was asked, how the answer is checked, what tends to go wrong."""

from dataclasses import dataclass

HARD = {11, 29, 47, 53}
FIRST_DRAFT_SLIPS = {2, 7, 14, 19, 26, 33, 38, 44, 51, 58}
SLIPS_A_SMALL_CHANGE_AVOIDS = {2, 7, 19, 26, 44, 51, 58}
TEMPTS_A_COPY = {0, 4, 8, 10, 14, 15, 17, 21, 24, 27, 31, 35, 38, 40, 42}
NEGATIVE_NOT_MENTIONED = {5, 12, 18, 30, 41, 49}


@dataclass(frozen=True)
class Kind:
    name: str
    ask: str
    args: str
    module: str
    shared: str
    copied: str
    wrong: str
    inputs: tuple
    bad: tuple


KINDS = (
    Kind("volume_weight", "Volume weight of one box size, times a count of {k}, to 3 places", "length, width, height", "units",
         "round(length * width * height * {k} / units.VOLUME_DIVISOR, 3)",
         "round(length * width * height * {k} / 5000, 3)",
         "round(length * width * width * {k} / units.VOLUME_DIVISOR, 3)",
         ((40, 30, 20), (100, 50, 50)), ((-1, 30, 20),)),
    Kind("with_fuel", "An amount plus the fuel share and a handling fee of {k}.00", "amount", "surcharges",
         "units.round_money(amount * (1 + surcharges.FUEL_RATE) + {k})",
         "units.round_money(amount * 1.08 + {k})",
         "units.round_money((amount + {k}) * (1 + surcharges.FUEL_RATE))",
         ((10.0,), (250.0,)), ((-5.0,),)),
    Kind("at_least_minimum", "An amount plus {k}.00, never under the minimum charge", "amount", "rates",
         "units.round_money(max(amount + {k}, rates.MINIMUM_CHARGE))",
         "units.round_money(max(amount + {k}, 6.0))",
         "units.round_money(max(amount, rates.MINIMUM_CHARGE) + {k})",
         ((0.5,), (40.0,)), ((-2.0,),)),
    Kind("by_zone", "Base price of the postcode's zone plus {k}.00 per kilo", "postcode, kilos", "zones",
         "units.round_money(rates.BASE[zones.zone_of(postcode)] + {k} * kilos)",
         "units.round_money(rates.BASE[_zone(postcode)] + {k} * kilos)",
         "units.round_money(rates.BASE[zones.zone_of(postcode)] + {k} + kilos)",
         (("10115", 2.5), ("40210", 3.0)), (("10115", -1.0),)),
    Kind("with_tax", "An amount plus {k}.00 packing, then sales tax", "amount", "tax",
         "units.round_money((amount + {k}) * (1 + tax.VAT_RATE))",
         "units.round_money((amount + {k}) * 1.19)",
         "units.round_money(amount * (1 + tax.VAT_RATE) + {k})",
         ((10.0,), (99.0,)), ((-100.0,),)),
    Kind("eighth_share", "One eighth of an amount plus {k}.00, in cents", "amount", "units",
         "units.round_money(amount / 8 + {k})",
         "round(amount / 8 + {k}, 2)",
         "units.round_money((amount + {k}) / 8)",
         ((1.0,), (9.0,)), ((-8.0,),)),
)

COPIED_ZONES = '''

def _zone(postcode):
    zone = {"10": 1, "20": 2, "30": 3, "90": 4}.get(str(postcode)[:2])
    if zone is None:
        raise ValueError(f"no zone for postcode {postcode}")
    return zone
'''


@dataclass(frozen=True)
class Task:
    index: int
    kind: Kind
    k: int

    @property
    def number(self):
        return self.index + 1

    @property
    def name(self):
        return f"{self.kind.name}_{self.k}"

    @property
    def path(self):
        return f"parcel/quotes/{self.name}.py"

    @property
    def ask(self):
        text = self.kind.ask.format(k=self.k)
        if self.index not in NEGATIVE_NOT_MENTIONED:
            text += ". Refuse a negative input"
        return text + "."

    def code(self, copy, guard, wrong):
        kind = self.kind
        body = (kind.wrong if wrong else kind.copied if copy else kind.shared).format(k=self.k)
        used = [m for m in ("rates", "surcharges", "tax", "units", "zones") if f"{m}." in body]
        text = f"from parcel import {', '.join(used)}\n" if used else ""
        if copy and not wrong and kind.name == "by_zone":
            text += COPIED_ZONES
        text += f"\n\ndef quote({kind.args}):\n"
        if guard:
            number = {"length, width, height": "min(length, width, height)", "postcode, kilos": "kilos"}
            text += f"    if {number.get(kind.args, kind.args)} < 0:\n"
            text += '        raise ValueError("a negative input")\n'
        return text + f"    return {body}\n"


TASKS = tuple(Task(i, KINDS[i % 6], i // 6 + 1) for i in range(60))
