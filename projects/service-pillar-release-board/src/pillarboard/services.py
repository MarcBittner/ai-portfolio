from django.db import transaction

from .models import Booking, Message, Payment, Pillar, Slot, WorkItem

PRICE_CENTS = 14900
MIN_COVERAGE = 80
MAX_FLAKY = 2.0
STAGES = ["todo", "doing", "review", "release", "done"]
WIP_LIMITS = {"doing": 4, "review": 3, "release": 2}


def book(customer, zip3, hour, idem_key):
    existing = Booking.objects.filter(idem_key=idem_key).first()
    if existing:
        return existing, True
    with transaction.atomic():
        free = Slot.objects.select_related("pro").filter(hour=hour, taken=False)
        ranked = sorted(free, key=lambda s: (s.pro.zip3 != zip3, -s.pro.rating, s.pro_id))
        pick = ranked[0] if ranked else None
        if pick is None:
            b = Booking.objects.create(customer=customer, zip3=zip3, hour=hour, status="waitlisted", idem_key=idem_key, why=f"no professional is free at {hour}:00")
            Message.objects.create(booking=b, to=customer, body=f"No one is free at {hour}:00. You are on the waitlist and have not been charged.")
            return b, False
        near = pick.pro.zip3 == zip3
        pick.taken = True
        pick.save(update_fields=["taken"])
        why = f"{pick.pro.name}: {'same area' if near else 'nearest free area'}, rating {pick.pro.rating}"
        b = Booking.objects.create(customer=customer, zip3=zip3, hour=hour, status="confirmed", pro=pick.pro, idem_key=idem_key, why=why)
        Payment.objects.create(booking=b, amount_cents=PRICE_CENTS, state="authorized")
        Message.objects.create(booking=b, to=customer, body=f"Booked {pick.pro.name} at {hour}:00. ${PRICE_CENTS / 100:.2f} authorized, charged after the visit.")
        Message.objects.create(booking=b, to=pick.pro.name, body=f"New job at {hour}:00 in {zip3}.")
        return b, False


def gate(pillar):
    checks = [
        ("tests pass", pillar.tests_pass, "pass" if pillar.tests_pass else "a required test job is red"),
        ("coverage", pillar.coverage >= MIN_COVERAGE, f"{pillar.coverage}% (needs {MIN_COVERAGE}%)"),
        ("critical vulnerabilities", pillar.critical_vulns == 0, f"{pillar.critical_vulns} found (needs 0)"),
        ("flaky tests", float(pillar.flaky_pct) <= MAX_FLAKY, f"{pillar.flaky_pct}% (max {MAX_FLAKY}%)"),
        ("image scanned", pillar.image_scanned, "scanned" if pillar.image_scanned else "Docker image was not scanned"),
        ("migration reversible", pillar.migration_reversible, "reversible" if pillar.migration_reversible else "pending migration cannot be rolled back"),
    ]
    return {"pillar": pillar.name, "release": all(ok for _, ok, _ in checks), "checks": [{"name": n, "ok": ok, "detail": d} for n, ok, d in checks]}


def gate_all():
    return [gate(p) for p in Pillar.objects.order_by("name")]


def plan():
    items = list(WorkItem.objects.all())
    columns = []
    for stage in STAGES:
        here = [i for i in items if i.stage == stage]
        limit = WIP_LIMITS.get(stage)
        columns.append({
            "stage": stage, "limit": limit, "count": len(here), "over_limit": limit is not None and len(here) > limit,
            "waiting_days": sum(i.days_in_stage for i in here) if stage != "done" else 0,
            "items": [{"id": i.id, "title": i.title, "pillar": i.pillar, "days": i.days_in_stage, "waiting_on": i.waiting_on} for i in here],
        })
    open_cols = [c for c in columns if c["stage"] not in ("done", "todo")]
    worst = max(open_cols, key=lambda c: c["waiting_days"])
    on = {}
    for i in items:
        if i.waiting_on and i.stage == worst["stage"]:
            on[i.waiting_on] = on.get(i.waiting_on, 0) + i.days_in_stage
    top = max(on.items(), key=lambda kv: kv[1]) if on else None
    advice = f"Most waiting is in {worst['stage']} ({worst['waiting_days']} item-days)."
    if top:
        advice += f" {top[0].capitalize()} accounts for {top[1]} of them: add a second reviewer or an automatic check before building more."
    return {"columns": columns, "bottleneck": worst["stage"], "advice": advice}


def move(item_id, stage):
    if stage not in STAGES:
        return {"ok": False, "error": "unknown stage"}, 400
    item = WorkItem.objects.filter(id=item_id).first()
    if item is None:
        return {"ok": False, "error": "no such item"}, 404
    limit = WIP_LIMITS.get(stage)
    if limit is not None and item.stage != stage and WorkItem.objects.filter(stage=stage).count() >= limit:
        return {"ok": False, "error": f"{stage} is at its limit of {limit}: finish something there first"}, 409
    item.stage, item.days_in_stage, item.waiting_on = stage, 0, ""
    item.save()
    return {"ok": True}, 200
