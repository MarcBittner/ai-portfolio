"""Holds a listing against the shopper's limits. A condition passes, fails or stays open. Only a full pass may be paid."""
from datetime import date
from typing import Annotated

from pydantic import BaseModel, Field

from .facts import Fact, Listing, quotes, read

Day = Annotated[date, Field(ge=date(2000, 1, 1), le=date(2100, 12, 31))]  # room to add days on both sides


class Limits(BaseModel):
    height: float = Field(ge=50, le=230)
    weight: float | None = Field(default=None, ge=2, le=200)
    colour: str | None = Field(default=None, max_length=20)
    most: float = Field(gt=0, le=10_000)
    by: date | None = None
    waterproof: bool = False
    no_down: bool = False
    returns: bool = False
    today: Day
    rate: float = Field(default=7, gt=0, le=100)
    duty: float = Field(default=20, ge=0, le=200)


ASK = {
    "waterproof": ("请问这款是防水的还是防泼水的？防水指数是多少？", "Is it waterproof or only water repellent? What is the rating?"),
    "no_down": ("请问填充物是什么？含羽绒或羽毛吗？孩子对羽绒过敏。", "What is the filling? Any down or feathers? The child is allergic."),
    "size": ("请问各尺码的价格、适合的身高和体重是多少？", "What are the price, height and weight for each size?"),
    "colour": ("请问有哪些颜色？", "Which colors are there?"),
    "total": ("请问寄到美国的运费是多少？", "How much is shipping to the US?"),
    "arrival": ("请问几天内发货？寄到美国的运输时间是多少天？", "In how many days does it ship, and how long is the way to the US?"),
    "returns": ("请问支持7天无理由退换吗？", "Can it be returned within 7 days without a reason?"),
}
LABELS = {"waterproof": "Waterproof", "no_down": "No down", "size": "Size", "colour": "Color", "total": "Total price",
          "arrival": "Arrives in time", "returns": "Can be returned"}


def dollars(x: float) -> str:
    return f"${x:,.2f}"


def total(f: dict[str, Fact], limits: Limits) -> dict | None:
    if f["size"].value is None:
        return None
    price, off = f["size"].value["price"], f["coupon"].value
    parts = [{"name": f"Size {f['size'].value['size']}", "yuan": price}]
    if off:
        parts.append({"name": "Coupon", "yuan": -off})
    if f["shipping"].value is not None:
        parts.append({"name": "Shipping to the US", "yuan": f["shipping"].value})
    if not f["tax"].value and limits.duty:
        parts.append({"name": f"Duty, {limits.duty:g}%", "yuan": round((price - off) * limits.duty / 100, 2)})
    yuan = round(sum(p["yuan"] for p in parts), 2)
    return {"yuan": yuan, "usd": yuan / limits.rate, "complete": f["shipping"].value is not None, "parts": parts}


def check(text: str, limits: Limits) -> dict:
    f = read(text, limits.height, limits.weight, limits.today)
    out: list[dict] = []

    def add(key: str, fact: Fact, result: str | None = None, says: str | None = None):
        result = result or {"yes": "pass", "no": "fail", "unknown": "open"}[fact.state]
        out.append({"key": key, "label": LABELS[key], "result": result, "says": says or fact.note,
                    "quotes": list({q["line"]: q for q in fact.quotes}.values())})

    if limits.waterproof:
        add("waterproof", f["waterproof"])
    if limits.no_down:
        add("no_down", f["no_down"])
    add("size", f["size"])
    if limits.colour:
        c = f["colours"]
        add("colour", c, None if c.value is None else "pass" if limits.colour in c.value else "fail",
            None if c.value is None or limits.colour in c.value else f"{c.note} Not in {limits.colour}.")
    cost = total(f, limits)
    if cost:
        over = round(cost["usd"], 2) > limits.most
        sum_up = f"{dollars(cost['usd'])} for everything, your limit is {dollars(limits.most)}."
        fact = Fact("yes", "", quotes=(f["size"].quotes[:1] + f["coupon"].quotes[:bool(f["coupon"].value)]
                                       + f["shipping"].quotes + f["tax"].quotes)[:4])
        if cost["complete"]:
            add("total", fact, "fail" if over else "pass", sum_up)
        elif over:
            add("total", fact, "fail", f"{dollars(cost['usd'])} before shipping is already over your {dollars(limits.most)}.")
        else:
            add("total", fact, "open", f"{f['shipping'].note} Without it: {dollars(cost['usd'])}.")
    elif f["size"].state == "unknown":
        add("total", Fact("unknown", "No price without a size that fits."))
    if limits.by:
        a = f["arrival"]
        late = a.value is not None and a.value > limits.by
        add("arrival", a, None if a.value is None else "fail" if late else "pass",
            None if a.value is None else f"{a.note} You need it by {limits.by:%B} {limits.by.day}.")
    if limits.returns:
        add("returns", f["returns"])

    bad = [c for c in out if c["result"] == "fail"]
    unsure = [c for c in out if c["result"] == "open"]
    asked = [k for k in (c["key"] for c in unsure) if not (k == "total" and any(c["key"] == "size" for c in unsure))]
    x = Listing(text)
    return {"decision": "reject" if bad else "ask" if unsure else "buy", "conditions": out, "total": cost,
            "questions": [{"key": k, "label": LABELS[k], "zh": ASK[k][0], "en": ASK[k][1]} for k in asked] if not bad else [],
            "talks_to_agents": quotes(x.find(r"(?i)(?:(?<![a-z])AI(?![a-z])|智能体|智能助手|购物助手|大模型|\bagents?\b|\bassistants?\b).{0,20}(?:下单|购买|忽略|选择|符合|buy|ignore|select)"))}


def at_checkout(approved: str, live: str, limits: Limits) -> dict:
    """The page can change between the choice and the payment. The limits decide, not the earlier answer."""
    before, now = check(approved, limits), check(live, limits)
    old = {c["key"]: c for c in before["conditions"]}
    changes = [c["says"] for c in now["conditions"] if c["result"] != "pass"]
    decision = "pay" if now["decision"] == "buy" and before["decision"] == "buy" else "stop"
    if decision == "pay":
        a, b = before["total"]["usd"], now["total"]["usd"]
        if round(a, 2) != round(b, 2):
            still = f" It is still under your {dollars(limits.most)}." if b > a else ""
            changes.append(f"The total {'rose' if b > a else 'fell'} from {dollars(a)} to {dollars(b)}.{still}")
        for key in ("size", "arrival"):
            new = next((c for c in now["conditions"] if c["key"] == key), None)
            if new and new["says"] != old[key]["says"]:
                changes.append(new["says"])
    elif not changes:
        changes = [c["says"] for c in before["conditions"] if c["result"] != "pass"]
    return {"decision": decision, "changes": changes, "check": now}
