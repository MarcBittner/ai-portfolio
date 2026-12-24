"""What can happen to a delivery night: options, dispatch, a customer's change and a van's scans."""
import csv
import io
import math
import re
from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from . import sample
from .models import Bag, Entry, Night, Order, Partner, RoutePlan, RouteStep, Scan
from .routing import HUB, Job, Van, plan

SPEED_KMH = 24
DETOUR = 1.3  # streets are longer than the straight line
STOP, LOAD = 4, 5
KEEP_HOURS, MAX_NIGHTS = 3, 400
MAX_ORDERS, MAX_VANS = 24, 3

OPTIONS = {
    "go": "Leave on time without the late bags",
    "hold": "Hold the vans until the bags arrive",
    "return": "Leave on time, come back for the late bags",
}


class Refused(Exception):
    def __init__(self, status: int, detail: str, changed: list[str] | None = None):
        super().__init__(detail)
        self.status, self.detail, self.changed = status, detail, changed


def minutes(text: str, field: str = "time") -> int:
    m = re.fullmatch(r"\s*(\d{1,2}):(\d{2})\s*", str(text))
    if not m or int(m[1]) > 23 or int(m[2]) > 59:
        raise Refused(422, f"\"{str(text)[:20]}\" is not a {field} like 18:30.")
    return int(m[1]) * 60 + int(m[2])


def clock(m: int) -> str:
    return f"{m // 60:02d}:{m % 60:02d}"


def drive(a: tuple[float, float], b: tuple[float, float]) -> float:
    """Minutes between two points: the distance over the globe, longer for streets, at town speed."""
    la, lb = math.radians(a[0]), math.radians(b[0])
    h = math.sin((lb - la) / 2) ** 2 + math.cos(la) * math.cos(lb) * math.sin(math.radians(b[1] - a[1]) / 2) ** 2
    return 2 * 6371 * math.asin(math.sqrt(min(1, h))) * DETOUR / SPEED_KMH * 60


# ---------- a new night

def place(text: str) -> tuple[float, float]:
    try:
        lat, lon = (float(x) for x in text.split(","))
    except ValueError:
        raise Refused(422, "Write the hub as lat, lon, for example 40.0, -100.0.") from None
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise Refused(422, "The hub is not on the globe.")
    return lat, lon


def parse(text: str) -> list[dict]:
    rows = list(csv.DictReader(io.StringIO(text.replace("\x00", "").strip()), skipinitialspace=True))
    want = sample.HEADER.split(",")
    if not rows or [h.strip() for h in rows[0] if h is not None][:len(want)] != want:
        raise Refused(422, f"The first line must be: {sample.HEADER}")
    if len(rows) > MAX_ORDERS:
        raise Refused(422, f"{len(rows)} orders. One night holds up to {MAX_ORDERS}.")
    out, codes = [], set()
    for n, raw in enumerate(rows, 2):
        r = {k: (v or "").strip() for k, v in raw.items() if isinstance(k, str) and not isinstance(v, list)}
        where = f"Line {n}: "
        if None in raw or any(not r.get(k) for k in want if k != "part"):
            raise Refused(422, where + "a column is empty or there is one comma too many.")
        try:
            lat, lon = float(r["lat"]), float(r["lon"])
        except ValueError:
            raise Refused(422, where + "lat and lon must be numbers.") from None
        if not (-90 <= lat <= 90 and -180 <= lon <= 180):
            raise Refused(422, where + "lat or lon is not on the globe.")
        if r["order"] in codes:
            raise Refused(422, where + f"order {r['order'][:12]} is there twice.")
        codes.add(r["order"])
        try:
            start, end = minutes(r["from"]), minutes(r["to"])
        except Refused as e:
            raise Refused(422, where + e.detail) from None
        if end <= start:
            raise Refused(422, where + "the window ends before it starts.")
        bags = []
        for b in r["bags"].split(";"):
            what, at, partner = (x.strip() for x in b.partition("@"))
            if not (what and at and partner):
                raise Refused(422, where + "write each bag as what@partner, with a semicolon between bags.")
            bags.append((what[:30], partner[:40]))
        if len(r["order"]) > 12 or len(r["customer"]) > 40 or len(r["van"]) > 20 or len(bags) > 6:
            raise Refused(422, where + "a name is too long, or there are more than 6 bags.")
        out.append({"code": r["order"], "customer": r["customer"], "lat": lat, "lon": lon, "start": start, "end": end,
                    "van": r["van"], "part_ok": r.get("part", "").lower() in ("yes", "y", "true", "1"), "bags": bags})
    if len({r["van"] for r in out}) > MAX_VANS:
        raise Refused(422, f"One night holds up to {MAX_VANS} vans.")
    return out


def create() -> Night:
    stale = timezone.now() - timedelta(hours=KEEP_HOURS)
    Night.objects.filter(seen_at__lt=stale).delete()
    extra = list(Night.objects.order_by("-seen_at").values_list("id", flat=True)[MAX_NIGHTS - 1:])
    Night.objects.filter(id__in=extra).delete()
    with transaction.atomic():
        night = Night.objects.create(clock=0, leaves=0, ends=0, hub_lat=0, hub_lon=0)
        fill(night, sample.CSV)
    work_out(night.id)
    return night


def fill(night: Night, text: str, hub: tuple[float, float] = sample.HUB) -> None:
    rows = parse(text)
    for model in (Entry, Scan, RouteStep, RoutePlan, Order, Partner):
        model.objects.filter(night=night).delete()
    night.clock, night.leaves, night.ends = (minutes(x) for x in (sample.CLOCK, sample.LEAVES, sample.ENDS))
    night.hub_lat, night.hub_lon = hub
    night.applied = ""
    night.save()
    names = list(dict.fromkeys(p for r in rows for _, p in r["bags"]))
    if len(names) > 6:
        raise Refused(422, "One night holds up to 6 partners.")
    partners = {}
    for name in names:
        promised = minutes(sample.PARTNERS.get(name, "16:30"))
        ready = minutes(sample.LATE[1]) if name == sample.LATE[0] else promised
        partners[name] = Partner.objects.create(night=night, name=name, promised=promised, ready=ready)
        if ready > promised:
            say(night, name, f"Bags reach the hub at {clock(ready)}, not {clock(promised)}")
    for r in rows:
        bags = r.pop("bags")
        order = Order.objects.create(night=night, **r)
        Bag.objects.bulk_create([Bag(order=order, what=w, partner=partners[p]) for w, p in bags])


def say(night: Night, who: str, text: str) -> None:
    Entry.objects.create(night=night, at=night.clock, who=who[:20], text=text)


def locked(night_id) -> Night:
    night = Night.objects.select_for_update().filter(id=night_id).first()
    if not night:
        raise Refused(404, "This night is no longer on the server.")
    return night


def tick(night: Night, at: int = 0) -> None:
    night.clock = min(max(night.clock + 1, at), 24 * 60 - 1)
    night.save()


# ---------- dispatch

def seen_now(night: Night) -> dict:
    return {"orders": {o.code: o.version for o in night.orders.all()},
            "partners": {p.name: p.ready for p in night.partners.all()}}


def work_out(night_id) -> None:
    """The search runs without a lock. What it was worked out from is stored, and dispatch compares it later."""
    with transaction.atomic():
        night = locked(night_id)
        _not_started(night)
        seen = seen_now(night)
        orders = [o for o in night.orders.prefetch_related("bags__partner") if o.moved_by != "customer"]
    where = {o.code: (o.lat, o.lon) for o in orders} | {HUB: (night.hub_lat, night.hub_lon)}
    dist = {(a, b): drive(where[a], where[b]) for a in where for b in where}
    jobs = []
    for o in orders:
        late = [b.partner.ready for b in o.bags.all() if b.partner.ready > night.leaves]
        jobs.append(Job(o.code, o.van, o.start, o.end, max(late) if late else None,
                        o.part_ok and 0 < len(late) < len(o.bags.all())))
    vans = [Van(v, night.leaves, night.ends) for v in sorted({o.van for o in night.orders.all()})]
    options = []
    any_late = any(j.ready for j in jobs)
    for key in OPTIONS if any_late else ["go"]:
        p = plan(jobs, vans, lambda a, b: dist[a, b], key, STOP, LOAD)
        options.append({
            "key": key, "title": OPTIONS[key] if any_late else "Leave on time, no bags are late",
            "kept": len(jobs) - len(p.moved) - len(p.partial), "of": len(jobs), "partial": p.partial, "moved": p.moved,
            "back": clock(min(max(p.finish.values(), default=night.leaves), 1439)), "complete": p.complete,
            "vans": {v: [vars(s) | {"clock": clock(s.at)} for s in steps] for v, steps in p.vans.items()}})
    # The plan that comes back counts only when it is better: coming back costs driving.
    order = {"go": 2, "return": 1, "hold": 0}
    best = max(options, key=lambda o: (o["kept"], len(o["partial"]), order[o["key"]]))["key"]
    with transaction.atomic():
        night = locked(night_id)
        _not_started(night)
        last = night.plans.order_by("-number").first()
        night.plans.all().delete()
        tick(night)
        RoutePlan.objects.create(night=night, number=last.number + 1 if last else 1, made_at=night.clock,
                                 options=options, best=best, seen=seen)


def _not_started(night: Night) -> None:
    if night.steps.filter(state="done", kind="load").exists():
        raise Refused(409, "A van has already loaded. Tonight's routes can no longer change.")


def differences(night: Night, p: RoutePlan) -> list[str]:
    out = []
    now = seen_now(night)
    for o in night.orders.all():
        if p.seen["orders"].get(o.code) != o.version:
            out.append(f"Order {o.code}, {o.customer}: the customer changed it to "
                       + (f"{o.evening}" if o.evening == "tomorrow" or not o.part_ok
                          else "tonight, part of it first is fine"))
    for name, ready in now["partners"].items():
        if p.seen["partners"].get(name) != ready:
            out.append(f"{name}: bags now reach the hub at {clock(ready)}")
    return out


@transaction.atomic
def dispatch(night_id, number: int, key: str) -> None:
    night = locked(night_id)
    _not_started(night)
    p = night.plans.filter(number=number).first()
    if not p:
        raise Refused(409, "These options were replaced by newer ones. Look at them again.")
    changed = differences(night, p)
    if changed:
        raise Refused(409, "Nothing was sent to the vans. Something changed after these routes were worked out.", changed)
    option = next((o for o in p.options if o["key"] == key), None)
    if not option:
        raise Refused(422, "There is no such option.")
    tick(night)
    night.steps.all().delete()
    orders = {o.code: o for o in night.orders.all()}
    for van, steps in option["vans"].items():
        for i, s in enumerate(steps):
            RouteStep.objects.create(night=night, van=van, position=i, kind=s["kind"], order=orders.get(s["order"]),
                                     at=s["at"], part=s["part"])
    for o in orders.values():
        if o.moved_by == "customer":
            continue
        moved = o.code in option["moved"]
        o.evening, o.moved_by = ("tomorrow", "dispatch") if moved else ("tonight", "")
        o.save(update_fields=["evening", "moved_by"])
    night.applied = key
    night.save()
    say(night, "Dispatch", f"Sent to the vans: {option['title'].lower()}. {option['kept']} of {option['of']} in full"
        + (f", part of {', '.join(option['partial'])}" if option["partial"] else "")
        + (f", tomorrow: {', '.join(option['moved'])}" if option["moved"] else ""))


# ---------- partner, customer and van

@transaction.atomic
def partner_time(night_id, name: str, ready: str) -> None:
    night = locked(night_id)
    _not_started(night)
    p = night.partners.filter(name=name).first()
    if not p:
        raise Refused(404, "There is no such partner tonight.")
    at = minutes(ready)
    if at != p.ready:
        tick(night)
        p.ready = at
        p.save()
        say(night, p.name, f"Bags reach the hub at {clock(at)}")


@transaction.atomic
def customer(night_id, code: str, wish: str) -> None:
    night = locked(night_id)
    o = night.orders.filter(code=code).first()
    if not o:
        raise Refused(404, "There is no such order tonight.")
    if o.delivered_at:
        raise Refused(409, f"This order was delivered at {clock(o.delivered_at)}.")
    tick(night)
    step = night.steps.filter(order=o).first()
    if wish == "tomorrow":
        if o.moved_by == "customer":
            return
        o.evening, o.moved_by = "tomorrow", "customer"
        if step and step.state == "open":
            step.state = "skipped"
            step.save()
        text = "Not home tonight, bring it tomorrow"
    elif wish in ("tonight", "part"):
        if night.applied:
            raise Refused(409, "Tonight's routes are already with the vans. Ask dispatch to plan again.")
        if wish == "tonight":
            o.evening, o.moved_by, text = "tonight", "", "Tonight is fine again"
        else:
            o.part_ok, text = True, "Bring what is ready tonight, the rest tomorrow"
    else:
        raise Refused(422, "The customer can choose tonight, tomorrow or part.")
    o.version += 1
    o.save()
    say(night, o.customer, f"Order {o.code}: {text}")


@transaction.atomic
def scans(night_id, van: str, items: list[dict]) -> list[dict]:
    """Takes what a phone collected, oldest first. A bag that was handed over stays handed over."""
    night = locked(night_id)
    results = []
    for it in sorted(items, key=lambda i: (i["at"], i["position"])):
        step = night.steps.filter(van=van, position=it["position"]).select_related("order").first()
        if not step:
            results.append({"id": str(it["id"]), "result": "refused", "text": "This step is not on the van's route."})
            continue
        _, new = Scan.objects.get_or_create(id=it["id"], defaults={
            "night": night, "van": van, "position": it["position"], "taken_at": it["at"]})
        if not new or step.state == "done":
            results.append({"id": str(it["id"]), "result": "repeat", "text": "Already recorded, not counted twice."})
            continue
        text, result = _load(night, step, it.get("orders")) if step.kind == "load" else _deliver(night, step, it["at"])
        if result == "refused":
            Scan.objects.filter(id=it["id"]).delete()
        results.append({"id": str(it["id"]), "result": result, "text": text})
        if result != "refused":
            tick(night, it["at"])
            say(night, van, text)
    return results


def _bags(step: RouteStep, night: Night) -> list[Bag]:
    bags = list(step.order.bags.select_related("partner"))
    return [b for b in bags if b.partner.ready <= night.leaves] if step.part else bags


def _load(night: Night, step: RouteStep, loaded: list[str] | None) -> tuple[str, str]:
    """The phone says which orders it loaded: without signal it may have taken one the customer had just postponed."""
    n = 0
    for s in night.steps.filter(van=step.van, position__gt=step.position).select_related("order"):
        if s.kind == "load":
            break
        if s.order.code not in loaded if loaded is not None else s.state == "skipped":
            continue
        for b in _bags(s, night):
            b.place, n = "van", n + 1
            b.save()
    step.state = "done"
    step.save()
    return f"Loaded {n} {'bag' if n == 1 else 'bags'} at the hub", "ok"


def _deliver(night: Night, step: RouteStep, at: int) -> tuple[str, str]:
    o = step.order
    o.refresh_from_db()
    bags = [b for b in _bags(step, night) if b.place == "van"]
    if not bags:
        return f"Order {o.code} is not on this van yet. Load at the hub first.", "refused"
    for b in bags:
        b.place = "customer"
        b.save()
    skipped = step.state == "skipped"
    step.state = "done"
    step.save()
    o.delivered_at = at
    left = o.bags.exclude(place="customer").count()
    text = f"Order {o.code} delivered to {o.customer} at {clock(at)}"
    if skipped:
        o.evening, o.moved_by = "tonight", ""
        text += ". The customer had asked for tomorrow, but the bags are already there. Tomorrow's visit is cancelled"
    if left:
        text += f". {left} {'bag follows' if left == 1 else 'bags follow'} tomorrow"
    o.save()
    return text, "conflict" if skipped else "ok"


# ---------- what the page shows

def state(night: Night) -> dict:
    orders = list(night.orders.prefetch_related("bags__partner"))
    p = night.plans.order_by("-number").first()
    partners = list(night.partners.prefetch_related("bags"))
    return {
        "id": str(night.id), "clock": clock(night.clock), "leaves": clock(night.leaves), "ends": clock(night.ends),
        "applied": night.applied,
        "started": any(s.state == "done" for s in night.steps.all()),
        "partners": [{"name": x.name, "promised": clock(x.promised), "ready": clock(x.ready), "late": x.ready > night.leaves,
                      "bags": len(x.bags.all()), "orders": len({b.order_id for b in x.bags.all()})} for x in partners],
        "orders": [{
            "code": o.code, "customer": o.customer, "from": clock(o.start), "to": clock(o.end), "van": o.van,
            "part_ok": o.part_ok, "evening": o.evening, "moved_by": o.moved_by,
            "delivered_at": clock(o.delivered_at) if o.delivered_at else None,
            "late": any(b.partner.ready > night.leaves for b in o.bags.all()),
            "bags": [{"what": b.what, "partner": b.partner.name, "place": b.place,
                      "late": b.partner.ready > night.leaves} for b in o.bags.all()]} for o in orders],
        "plan": {"number": p.number, "made_at": clock(p.made_at), "options": p.options, "best": p.best,
                 "changed": [] if night.applied else differences(night, p)} if p else None,
        "steps": [{"van": s.van, "position": s.position, "kind": s.kind, "order": s.order.code if s.order else "",
                   "at": s.at, "clock": clock(s.at), "part": s.part, "state": s.state}
                  for s in night.steps.select_related("order")],
        "log": [{"at": clock(e.at), "who": e.who, "text": e.text} for e in night.log.order_by("-id")[:40]],
    }
