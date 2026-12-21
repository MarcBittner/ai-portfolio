import datetime as dt
import json
import pathlib

from django.db import connection
from django.http import HttpResponse, JsonResponse, StreamingHttpResponse
from django.views.decorators.http import require_GET

from . import data, diagnose, service
from .models import Transaction

API_KEY = "demo-key-1234"
INDEX = pathlib.Path(__file__).parent / "static" / "index.html"


def authed(request):
    return request.headers.get("X-Api-Key") == API_KEY


def deny():
    return JsonResponse({"error": "missing or wrong X-Api-Key"}, status=401)


def intarg(request, name, default, lo, hi):
    try:
        v = int(request.GET.get(name, default))
    except ValueError:
        return None
    return v if lo <= v <= hi else None


@require_GET
def health(request):
    return JsonResponse({"ok": True})


@require_GET
def home(request):
    return HttpResponse(INDEX.read_text(), content_type="text/html")


@require_GET
def transactions(request):
    if not authed(request):
        return deny()
    merchant = intarg(request, "merchant", 1, 1, data.N_MERCHANTS)
    limit = intarg(request, "limit", 25, 1, 200)
    if merchant is None or limit is None:
        return JsonResponse({"error": "merchant 1-40, limit 1-200"}, status=400)
    after = None
    cur = request.GET.get("cursor")
    if cur:
        try:
            ts, tid = cur.split("|")
            after = (dt.datetime.fromisoformat(ts), int(tid))
        except ValueError:
            return JsonResponse({"error": "bad cursor"}, status=400)
    with service.measure() as m:
        items, nxt = service.page_keyset(merchant, limit, after)
        body = {"data": [service.row(t) for t in items], "next_cursor": nxt}
    resp = JsonResponse(body)
    resp["X-Query-Count"] = str(len(m["queries"]))
    resp["X-Query-Ms"] = str(m["ms"])
    return resp


@require_GET
def paging(request):
    merchant = intarg(request, "merchant", 1, 1, data.N_MERCHANTS)
    depth = intarg(request, "depth", 0, 0, 100000)
    if merchant is None or depth is None:
        return JsonResponse({"error": "merchant 1-40, depth 0-100000"}, status=400)
    total = Transaction.objects.filter(merchant_id=merchant).count()
    with data.LOCK:
        both = service.compare_paging(merchant, min(depth, max(total - 60, 0)))
    return JsonResponse({"merchant": merchant, "rows_for_merchant": total, "depth": depth, **both})


@require_GET
def debug(request):
    with data.LOCK:
        return _debug(request)


def _debug(request):
    scenario = request.GET.get("scenario")
    fixed = request.GET.get("fixed") == "1"
    merchant = intarg(request, "merchant", 1, 1, data.N_MERCHANTS)
    if scenario not in ("n_plus_one", "missing_index") or merchant is None:
        return JsonResponse({"error": "scenario n_plus_one|missing_index"}, status=400)
    if scenario == "n_plus_one":
        rows, m = service.list_with_names(merchant, fixed)
        p = data.plan("select * from desk_transaction where merchant_id=%s order by ts, id limit 50", [merchant])
        shown = {"rows": len(rows), "sample": rows[:2]}
        present = True
    else:
        shown, m, p, present = service.merchant_lookup(merchant, fixed)
    return JsonResponse({"scenario": scenario, "fixed": fixed, "queries": len(m["queries"]), "ms": m["ms"], "sql_sample": m["queries"][:3], "plan": p, "result": shown, "findings": diagnose.finding(len(m["queries"]), p), "index_present": present})


@require_GET
def export_daily(request):
    if not authed(request):
        return deny()
    day = request.GET.get("day", "2026-10-01")
    try:
        d = dt.date.fromisoformat(day)
    except ValueError:
        return JsonResponse({"error": "day must be YYYY-MM-DD"}, status=400)
    qs = Transaction.objects.filter(ts__gte=dt.datetime.combine(d, dt.time.min), ts__lt=dt.datetime.combine(d + dt.timedelta(days=1), dt.time.min)).order_by("id")

    def lines():
        for t in qs.iterator(chunk_size=500):
            yield json.dumps(service.row(t)) + "\n"

    resp = StreamingHttpResponse(lines(), content_type="application/x-ndjson")
    resp["X-Export-Day"] = day
    return resp


@require_GET
def export_summary(request):
    day = request.GET.get("day", "2026-10-01")
    try:
        dt.date.fromisoformat(day)
    except ValueError:
        return JsonResponse({"error": "day must be YYYY-MM-DD"}, status=400)
    rows = service.brand_summary(day)
    return JsonResponse({"day": day, "settled_by_brand": rows, "total_rows_in_table": Transaction.objects.count(), "connection_vendor": connection.vendor})
