import contextlib
import time

from django.db import connection
from django.db.models import Count, Sum

from .data import has_index, plan, set_index
from .models import Transaction


@contextlib.contextmanager
def measure():
    q = []

    def wrap(execute, sql, params, many, context):
        q.append(sql)
        return execute(sql, params, many, context)

    m = {"queries": q, "ms": 0.0}
    t = time.perf_counter()
    with connection.execute_wrapper(wrap):
        yield m
    m["ms"] = round((time.perf_counter() - t) * 1000, 2)


def row(t):
    return {"id": t.id, "merchant": t.merchant_id, "ts": t.ts.isoformat(), "amount_cents": t.amount_cents, "brand": t.card_brand, "status": t.status}


KEYSET_SQL = "select * from desk_transaction where merchant_id=%s and (ts, id) > (%s, %s) order by ts, id limit %s"
OFFSET_SQL = "select * from desk_transaction where merchant_id=%s order by ts, id limit %s offset %s"


def page_keyset(merchant, limit, after=None):
    qs = Transaction.objects.filter(merchant_id=merchant)
    if after:
        qs = qs.extra(where=["(ts, id) > (%s, %s)"], params=[after[0], after[1]])
    items = list(qs.order_by("ts", "id")[: limit + 1])
    nxt = None
    if len(items) > limit:
        items = items[:limit]
        last = items[-1]
        nxt = f"{last.ts.isoformat()}|{last.id}"
    return items, nxt


def page_offset(merchant, limit, offset):
    return list(Transaction.objects.filter(merchant_id=merchant).order_by("ts", "id")[offset : offset + limit])


def best_ms(fn, runs=5):
    best = None
    for _ in range(runs):
        with measure() as m:
            out = fn()
        best = m["ms"] if best is None else min(best, m["ms"])
    return out, best, len(m["queries"])


def compare_paging(merchant, depth, limit=50):
    anchor = page_offset(merchant, 1, max(depth - 1, 0))
    after = (anchor[0].ts, anchor[0].id) if anchor else None
    items, ms, q = best_ms(lambda: page_offset(merchant, limit, depth))
    off = {"ms": ms, "queries": q, "rows": len(items), "plan": plan(OFFSET_SQL, [merchant, limit, depth])}
    items, ms, q = best_ms(lambda: page_keyset(merchant, limit, after)[0])
    key = {"ms": ms, "queries": q, "rows": len(items), "plan": plan(KEYSET_SQL, [merchant, str(after[0]), after[1], limit] if after else [merchant, "", 0, limit])}
    return {"offset": off, "keyset": key}


def list_with_names(merchant, fixed):
    qs = Transaction.objects.filter(merchant_id=merchant).order_by("ts", "id")
    if fixed:
        qs = qs.select_related("merchant")
    with measure() as m:
        data = [{**row(t), "merchant_name": t.merchant.name} for t in qs[:50]]
    return data, m


def merchant_lookup(merchant, fixed):
    sql = "select count(*), sum(amount_cents) from desk_transaction where merchant_id=%s and ts>=%s"
    p = [merchant, "2026-10-01"]

    def run():
        with connection.cursor() as c:
            c.execute(sql, p)
            return c.fetchone()

    set_index(fixed)
    try:
        (n, total), ms, q = best_ms(run)
        pl = plan(sql, p)
        present = has_index()
    finally:
        set_index(True)
    return {"count": n, "sum_cents": total or 0}, {"ms": ms, "queries": [sql] * q}, pl, present


def brand_summary(day):
    qs = Transaction.objects.filter(ts__gte=f"{day} 00:00:00", ts__lt=f"{day} 23:59:59.999999", status="settled")
    return list(qs.values("card_brand").annotate(n=Count("id"), total=Sum("amount_cents")).order_by("card_brand"))
