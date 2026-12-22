"""Before and after measurements run live against the seeded database."""

import time

from django.db import connection, transaction
from django.db.models import Count
from django.test.utils import CaptureQueriesContext

from .models import Device

PAGE = 50


def naive_rows():
    return [
        {"name": d.name, "site": d.rack.site.name, "type": d.device_type.model, "interfaces": d.interfaces.count()}
        for d in Device.objects.order_by("pk")[:PAGE]
    ]


def tuned_rows():
    qs = Device.objects.select_related("rack__site", "device_type").annotate(n=Count("interfaces")).order_by("pk")[:PAGE]
    return [{"name": d.name, "site": d.rack.site.name, "type": d.device_type.model, "interfaces": d.n} for d in qs]


def measure(fn):
    with CaptureQueriesContext(connection) as ctx:
        start = time.perf_counter()
        rows = fn()
        ms = (time.perf_counter() - start) * 1000
    return {"queries": len(ctx.captured_queries), "ms": round(ms, 1), "rows": rows}


def orm_comparison():
    slow, fast = measure(naive_rows), measure(tuned_rows)
    same = slow.pop("rows") == fast.pop("rows")
    return {"naive": slow, "tuned": fast, "same_result": same, "page": PAGE}


def explain(cur, prefix, use_index):
    # Planner switches are transaction-local: nothing is dropped and no other request is affected.
    for flag in ("enable_indexscan", "enable_bitmapscan", "enable_indexonlyscan"):
        cur.execute(f"SET LOCAL {flag} = {'on' if use_index else 'off'}")
    cur.execute("EXPLAIN (ANALYZE, BUFFERS) SELECT count(*) FROM dcim_ipaddress WHERE address <<= %s::inet", [prefix])
    lines = [r[0] for r in cur.fetchall()]
    ms = next(float(line.split(":")[1].split()[0]) for line in lines if line.startswith("Execution Time"))
    return {"ms": ms, "plan": lines}


def index_comparison(prefix):
    with transaction.atomic(), connection.cursor() as cur:
        without = explain(cur, prefix, False)
        with_index = explain(cur, prefix, True)
        cur.execute("SELECT reltuples::bigint FROM pg_class WHERE relname = 'dcim_ipaddress'")
        total = cur.fetchone()[0]
    return {"prefix": prefix, "table_rows": total, "without_index": without, "with_index": with_index}
