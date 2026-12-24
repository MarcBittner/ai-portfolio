"""The signed rules as sentences a planner can read back."""

from .landing import NAMES
from .models import LeaveOut, MapCustomer, MapItem, MixBasis, SetPack, State

BASIS = {
    "recorded": "what the other two ERPs shipped to that customer line by line",
    "channel": "the history of all customers in the same channel",
    "all": "the history of all customers",
}


UNITS = {"KAR": "case (KAR)", "CS": "case (CS)", "ST": "piece (ST)"}


def short(item: str) -> str:
    """SAP pads item and customer numbers with zeros; people read them without."""
    return item.lstrip("0") or item


def sentences(state: State, masters: dict) -> list[str]:
    customers = {c["key"]: c["name"] for c in masters["customers"]}
    out = []
    for d in state.decisions:
        if isinstance(d, MapItem):
            out.append(f"{NAMES[d.source]} item {short(d.item)} is SKU {d.sku}.")
        elif isinstance(d, LeaveOut):
            out.append(f"{NAMES[d.source]} item {short(d.item)} is left out of planning: {d.reason}")
        elif isinstance(d, SetPack):
            checked = " The unusual price was checked and is right." if d.confirmed else ""
            out.append(
                f"{NAMES[d.source]} item {short(d.item)}: 1 {UNITS.get(d.unit, d.unit)} is {d.eaches} eaches.{checked}"
            )
        elif isinstance(d, MapCustomer):
            out.append(f"{NAMES[d.source]} customer {short(d.customer)} belongs to {customers.get(d.key, d.key)}.")
        elif isinstance(d, MixBasis):
            who = customers.get(d.customer, d.customer)
            out.append(f"{who} has no {d.family} item history, so its totals are split by {BASIS[d.basis]}.")
    return out
