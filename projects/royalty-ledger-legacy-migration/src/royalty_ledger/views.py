from pathlib import Path

from django.http import HttpResponse, JsonResponse
from django.test import Client
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST

from . import contracts, legacy, service
from .models import LegacyUsage, Line, Quarantine, SyncRun, Usage

SUNSET = "Wed, 30 Jun 2027 00:00:00 GMT"
LEGACY_STATUS = {"paid": "P", "held": "H", "escrow": "E"}


def _error(status: int, code: str, message: str) -> JsonResponse:
    return JsonResponse({"error": {"code": code, "message": message}}, status=status)


def _money(cents: int) -> str:
    return f"{cents // 100}.{cents % 100:02d}"


def _v1(line: Line) -> dict:
    return {"id": line.id, "owner": line.owner, "period": line.run.period.strftime("%Y-%m"),
            "amount": _money(line.amount_cents), "status": LEGACY_STATUS[line.status]}


def _v2(line: Line) -> dict:
    run = line.run
    return {"id": line.id, "owner": line.owner, "period": run.period.strftime("%Y-%m"),
            "amount": {"cents": line.amount_cents, "currency": "USD"}, "status": line.status,
            "usage_count": line.usage_count,
            "run": {"id": run.id, "rule_version": run.rule_version, "stale": service.is_stale(run)}}


def _deprecate(resp: JsonResponse) -> JsonResponse:
    resp["Deprecation"] = "true"
    resp["Sunset"] = SUNSET
    resp["Link"] = '</api/v2/statements>; rel="successor-version"'
    return resp


def _current_lines():
    return Line.objects.select_related("run").filter(run__in=service.latest_runs())


def _page(request, ser):
    try:
        limit = min(max(int(request.GET.get("limit", 10)), 1), 50)
        cursor = int(request.GET.get("cursor", 0))
    except ValueError:
        return None
    qs = _current_lines().filter(id__gt=cursor).order_by("id")
    if owner := request.GET.get("owner"):
        qs = qs.filter(owner=owner)
    rows = list(qs[: limit + 1])
    more = len(rows) > limit
    rows = rows[:limit]
    return {"items": [ser(r) for r in rows], "next_cursor": rows[-1].id if more else None}


@require_GET
def list_v1(request):
    body = _page(request, _v1)
    if body is None:
        return _deprecate(JsonResponse({"error": "bad limit or cursor"}, status=400))
    return _deprecate(JsonResponse({"items": body["items"]}))


@require_GET
def get_v1(request, pk):
    line = _current_lines().filter(pk=pk).first()
    if line is None:
        return _deprecate(JsonResponse({"error": "not found"}, status=404))
    return _deprecate(JsonResponse(_v1(line)))


@require_GET
def list_v2(request):
    body = _page(request, _v2)
    if body is None:
        return _error(400, "bad_paging", "limit and cursor must be integers")
    return JsonResponse(body)


@require_GET
def get_v2(request, pk):
    line = _current_lines().filter(pk=pk).first()
    return JsonResponse(_v2(line)) if line else _error(404, "not_found", f"no statement line {pk}")


@require_GET
def openapi_doc(request, version):
    if version not in ("v1", "v2"):
        return _error(404, "unknown_version", "versions are v1 and v2")
    return JsonResponse(contracts.openapi(version))


@require_GET
def legacy_rows(request):
    rows = list(LegacyUsage.objects.order_by("legacy_id").values(
        "legacy_id", "shard", "service", "period_raw", "isrc_raw", "plays_raw", "payout_cents"))
    return JsonResponse({"total": len(rows), "items": rows[:12]})


@csrf_exempt
@require_POST
def ops_sync(request):
    return JsonResponse({**service.sync(), "quarantine": list(
        Quarantine.objects.order_by("legacy_id").values("legacy_id", "reason"))})


@require_GET
def ops_reconcile(request):
    return JsonResponse(service.reconcile())


@csrf_exempt
@require_POST
def ops_legacy_writes(request):
    return JsonResponse({"applied": legacy.apply_legacy_writes()})


@csrf_exempt
@require_POST
def ops_allocate(request):
    if not Usage.objects.exists():
        return _error(409, "nothing_migrated", "run the sync first")
    return JsonResponse(service.allocate_all())


@require_GET
def ops_parity(request):
    return JsonResponse(service.parity())


@csrf_exempt
@require_POST
def ops_scale(request):
    try:
        n = int(request.GET.get("n", 50000))
    except ValueError:
        return _error(400, "bad_n", "n must be an integer")
    return JsonResponse(service.scale(n))


@csrf_exempt
@require_POST
def ops_reset(request):
    service.reset()
    return JsonResponse({"reset": True})


@require_GET
def contract_check(request):
    """Calls the live endpoints and validates each response body against the published schema."""
    first = _current_lines().order_by("id").first()
    if first is None:
        return JsonResponse({"checked": [], "note": "no statements yet; run the sync and the allocation first"})
    client = Client()
    cases = [
        ("/api/v1/statements", contracts.PAGE_V1),
        (f"/api/v1/statements/{first.id}", contracts.STATEMENT_V1),
        ("/api/v2/statements", contracts.PAGE_V2),
        (f"/api/v2/statements/{first.id}", contracts.STATEMENT_V2),
        ("/api/v2/statements/0", contracts.ERROR_V2),
        ("/api/v2/statements?limit=x", contracts.ERROR_V2),
    ]
    checked = []
    for path, schema in cases:
        resp = client.get(path)
        errors = contracts.validate(schema, resp.json())
        checked.append({"method": "GET", "path": path, "status": resp.status_code, "valid": not errors,
                        "errors": errors[:3], "deprecated": resp.headers.get("Deprecation") == "true"})
    return JsonResponse({"checked": checked, "all_valid": all(c["valid"] for c in checked)})


@require_GET
def health(request):
    return JsonResponse({"ok": True, "syncs": SyncRun.objects.count()})


@require_GET
def index(request):
    return HttpResponse((Path(__file__).parent / "index.html").read_text(), content_type="text/html")
