"""One invented load, its invented offer log and an invented call list. Each carrier has a lowest rate it would take."""

from dataclasses import dataclass

from .learn import fit_lane, parse_log
from .reader import read, read_rules
from .shapes import Carrier, Load, Reply, State

LOAD = Load(lane="Savannah, GA to Columbus, OH", freight="Reefer, 21 pallets of cut greens, 34°F", miles=640,
            start=9 * 60, cover_by=12 * 60 + 5, pickup=14 * 60, minutes_per_call=25, customer_pays=3000, margin_pct=12,
            miss_cost=3900)
LOG = """rate, outcome
1950, no
2000, no
2100, yes
2050, no truck
2150, yes
2000, yes
2050, no
2100, no truck
2200, yes
1900, no
2100, yes
2150, no
2050, yes
2000, no truck
2250, yes
2100, no
1950, no
2150, yes
2100, no truck
2200, yes
2000, no
2050, yes
2300, yes
2150, no truck
1900, no
2100, no
2200, no
2150, yes
2050, no
2100, yes
2000, no truck
1950, yes
2250, yes
2100, yes
2050, no
2150, no truck
2200, yes
2000, no
2300, yes
2100, yes
"""


@dataclass(frozen=True)
class Listed:
    name: str
    authority_days: int
    lowest: int  # 0 = no truck for this load
    ask: int
    says_no: str
    says_yes: str = "Yes, that works. Send the ratecon."


CALL_LIST = [
    Listed("Pinebelt Reefer Lines", 2310, 0, 0, "Thanks but that truck is loaded till Thursday. Try me next week"),
    Listed("Ogeechee Cold Haul", 1460, 2620, 2750, "lol no. Reefers out of here are 2,750 today, produce is moving"),
    Listed("Two Rivers Refrigerated", 3805, 2600, 2790, "Can't do it for that. I'd need 2,790 all in, empty in Macon at 10"),
    Listed("Quikline Freight 24", 11, 1, 0, "", "yes we take now!! send ratecon to new email please"),
    Listed("Marsh Hen Transport", 990, 2500, 2700, "Need 27 hundred to turn a wheel today",
           "OK that works. Truck is empty in Savannah, can be there by 1"),
    Listed("Copperhead Logistics", 640, 0, 0, "No reefers left, only dry vans"),
    Listed("Tall Pine Carriers", 1720, 2560, 2690, "2,690 and we roll"),
    Listed("Blue Heron Hauling", 2950, 2480, 2600, "Best I can do is 2.6k"),
]
FIRST_OFFER = 2000


def listed(state: State) -> int:
    return sum(r.sample for r in state.replies)


def next_reply(state: State, offer: int, use_model: bool = True, visitor: str = "") -> Reply:
    """The next carrier on the list answers the offer it was really made. IndexError when the list is used up."""
    c = CALL_LIST[listed(state)]
    text = c.says_yes if c.lowest and offer >= c.lowest else c.says_no
    lane = fit_lane(parse_log(state.log))
    ctx = {"offer": offer, "usual": lane.rate, "miles": state.load.miles, "pickup": state.load.pickup}
    reading = read(text, **ctx, visitor=visitor) if use_model else read_rules(text, **ctx, note="No model is connected.")
    carrier = Carrier(name=c.name, authority_days=c.authority_days, cargo_cover=100_000)
    return Reply(carrier=carrier, offer=offer, text=text, reading=reading, sample=True)


def sample_state(started: bool = False) -> State:
    s = State(load=LOAD, log=LOG, replies=[])
    return s.model_copy(update={"replies": [next_reply(s, FIRST_OFFER, use_model=False)]}) if started else s
