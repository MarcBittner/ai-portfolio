import json
from pathlib import Path

from django.http import HttpResponse, JsonResponse
from django.test import Client
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST

from . import contracts, legacy, service
from .models import Application, LegacyRecord, SyncRun

SUNSET = "Wed, 30 Jun 2027 00:00:00 GMT"
LEGACY_STATUS = {"pending": "P", "approved": "A", "denied": "D", "referred": "R"}


def _error(status: int, code: str, message: str) -> JsonResponse:
    return JsonResponse({"error": {"code": code, "message": message}}, status=status)


def _v1(a: Application) -> dict:
    return {
        "id": a.id, "legacy_id": a.legacy_id, "name": f"{a.given_name} {a.family_name}",
        "dob": a.birth_date.isoformat(), "country": a.country, "visa_class": a.category,
        "status": LEGACY_STATUS[a.status],
    }


def _v2(a: Application) -> dict:
    d = a.decisions.first()
    return {
        "id": a.id, "legacy_id": a.legacy_id,
        "applicant": {"given_name": a.given_name, "family_name": a.family_name,
                      "birth_date": a.birth_date.isoformat()},
        "country": a.country, "category": a.category, "status": a.status, "filed_on": a.filed_on.isoformat(),
        "decision": None if d is None else {
            "outcome": d.outcome, "reasons": d.reasons, "rule_version": d.rule_version,
            "stale": d.source_checksum != a.source_checksum,
        },
    }


def _deprecate(resp: JsonResponse) -> JsonResponse:
    resp["Deprecation"] = "true"
    resp["Sunset"] = SUNSET
    resp["Link"] = '</api/v2/applications>; rel="successor-version"'
    return resp


def _page(request, ser):
    try:
        limit = min(max(int(request.GET.get("limit", 10)), 1), 50)
        cursor = int(request.GET.get("cursor", 0))
    except ValueError:
        return None
    qs = Application.objects.filter(id__gt=cursor).order_by("id")
    status = request.GET.get("status")
    if status:
        qs = qs.filter(status=status)
    rows = list(qs[: limit + 1])
    more = len(rows) > limit
    rows = rows[:limit]
    return {"items": [ser(a) for a in rows], "next_cursor": rows[-1].id if more else None}


@require_GET
def list_v1(request):
    body = _page(request, _v1)
    if body is None:
        return _deprecate(JsonResponse({"error": "bad limit or cursor"}, status=400))
    return _deprecate(JsonResponse({"items": body["items"]}))


@require_GET
def get_v1(request, pk):
    a = Application.objects.filter(pk=pk).first()
    if a is None:
        return _deprecate(JsonResponse({"error": "not found"}, status=404))
    return _deprecate(JsonResponse(_v1(a)))


@require_GET
def list_v2(request):
    body = _page(request, _v2)
    if body is None:
        return _error(400, "bad_paging", "limit and cursor must be integers")
    return JsonResponse(body)


@require_GET
def get_v2(request, pk):
    a = Application.objects.filter(pk=pk).first()
    return JsonResponse(_v2(a)) if a else _error(404, "not_found", f"no application {pk}")


@csrf_exempt
@require_POST
def adjudicate_v2(request, pk):
    a = Application.objects.filter(pk=pk).first()
    if a is None:
        return _error(404, "not_found", f"no application {pk}")
    _, created = service.adjudicate(a)
    return JsonResponse({"application": _v2(a), "created": created})


@require_GET
def openapi_doc(request, version):
    if version not in ("v1", "v2"):
        return _error(404, "unknown_version", "versions are v1 and v2")
    return JsonResponse(contracts.openapi(version))


@require_GET
def legacy_rows(request):
    rows = list(LegacyRecord.objects.order_by("legacy_id").values(
        "legacy_id", "shard", "name_raw", "dob_raw", "visa_class", "status_code", "stay_days"))
    return JsonResponse({"total": len(rows), "items": rows[:12]})


@csrf_exempt
@require_POST
def ops_sync(request):
    return JsonResponse(service.sync())


@require_GET
def ops_reconcile(request):
    return JsonResponse(service.reconcile())


@csrf_exempt
@require_POST
def ops_legacy_writes(request):
    return JsonResponse(legacy.simulate_writes())


@csrf_exempt
@require_POST
def ops_adjudicate_all(request):
    summary = {"approved": 0, "denied": 0, "referred": 0}
    for a in Application.objects.all():
        d, _ = service.adjudicate(a)
        summary[d.outcome] += 1
    return JsonResponse(summary)


@csrf_exempt
@require_POST
def ops_reset(request):
    service.reset()
    return JsonResponse({"reset": True})


@require_GET
def contract_check(request):
    """Calls the live endpoints and validates each response body against the published schema."""
    if not Application.objects.exists():
        return JsonResponse({"checked": [], "note": "no applications yet; run the sync first"})
    first = Application.objects.order_by("id").first().id
    client = Client()
    cases = [
        ("GET", "/api/v1/applications", contracts.PAGE_V1),
        ("GET", f"/api/v1/applications/{first}", contracts.APPLICATION_V1),
        ("GET", "/api/v2/applications", contracts.PAGE_V2),
        ("GET", f"/api/v2/applications/{first}", contracts.APPLICATION_V2),
        ("POST", f"/api/v2/applications/{first}/adjudicate", contracts.ADJUDICATE_V2),
        ("GET", "/api/v2/applications/0", contracts.ERROR_V2),
    ]
    checked = []
    for method, path, schema in cases:
        resp = client.generic(method, path)
        errors = contracts.validate(schema, json.loads(resp.content))
        checked.append({"call": f"{method} {path}", "http": resp.status_code, "valid": not errors, "errors": errors})
    return JsonResponse({"checked": checked, "all_valid": all(c["valid"] for c in checked)})


@require_GET
def health(request):
    return JsonResponse({"ok": True, "syncs": SyncRun.objects.count()})


@require_GET
def index(request):
    return HttpResponse((Path(__file__).parent / "index.html").read_text(), content_type="text/html")
