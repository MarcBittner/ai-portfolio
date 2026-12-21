import json
from pathlib import Path

from django.http import HttpResponse, JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from . import audit, integrations, service, state_rules
from .models import AuditEvent, Donation, PartnerMessage, Sku, StateRule

APP_DIR = Path(__file__).resolve().parent
STATIC_DIR = APP_DIR / "static"


def _error(status: int, code: str, message: str, **extra) -> JsonResponse:
    body = {"error": {"code": code, "message": message, **extra}}
    return JsonResponse(body, status=status)


def _service_error(exc: service.ServiceError) -> JsonResponse:
    extra = {"fields": exc.fields} if exc.fields else {}
    return _error(exc.status, exc.code, exc.message, **extra)


def _body(request) -> dict:
    if not request.body:
        return {}
    try:
        data = json.loads(request.body)
    except (ValueError, UnicodeDecodeError):
        raise service.ServiceError(400, "bad_json", "Request body must be JSON.") from None
    if not isinstance(data, dict):
        raise service.ServiceError(400, "bad_json", "Request body must be a JSON object.")
    return data


def _dt(value):
    return value.isoformat() if value else None


def _donation_dict(donation: Donation) -> dict:
    now = service.today()
    run = donation.screening_runs.order_by("-id").first()
    results_by_line = {r["line_id"]: r for r in run.results} if run else {}
    lines = []
    for line in donation.lines.select_related("sku").order_by("line_no"):
        result = results_by_line.get(line.id)
        lines.append(
            {
                "id": line.id,
                "line_no": line.line_no,
                "sku_id": line.sku_id,
                "sku_name": line.sku.name,
                "sku_form": line.sku.form,
                "sku_strength": line.sku.strength,
                "controlled": line.sku.controlled,
                "cold_chain": line.sku.cold_chain,
                "recalled": line.sku.recalled,
                "lot": line.lot,
                "expires_on": line.expires_on.isoformat(),
                "days_to_expiry": (line.expires_on - now).days,
                "quantity": line.quantity,
                "storage": line.storage,
                "cold_chain_validated": line.cold_chain_validated,
                "screen_outcome": line.screen_outcome,
                "recert_status": line.recert_status,
                "recertified_by": line.recertified_by,
                "recertified_at": _dt(line.recertified_at),
                "recert_note": line.recert_note,
                "checks": result["checks"] if result else [],
            }
        )
    screening = None
    if run:
        screening = {
            "id": run.id,
            "created_at": run.created_at.isoformat(),
            "rule_version": run.rule_version,
            "summary": run.summary,
            "results": [{k: v for k, v in r.items() if k != "fingerprint"} for r in run.results],
        }
    return {
        "id": donation.id,
        "reference": donation.reference,
        "donor_name": donation.donor_name,
        "donor_state": donation.donor_state,
        "destination_state": donation.destination_state,
        "donor_registered": donation.donor_registered,
        "contact_role": donation.contact_role,
        "intake_channel": donation.intake_channel,
        "status": donation.status,
        "submitted_at": _dt(donation.submitted_at),
        "screened_at": _dt(donation.screened_at),
        "rule_version": donation.rule_version,
        "lines": lines,
        "screening": screening,
    }


def _donations_payload() -> list[dict]:
    return [_donation_dict(d) for d in Donation.objects.prefetch_related("lines__sku", "screening_runs").order_by("id")]


@require_GET
def index(_request):
    return HttpResponse((APP_DIR / "index.html").read_text(), content_type="text/html")


@require_GET
def static_app(_request):
    path = STATIC_DIR / "app.js"
    if not path.exists():
        return HttpResponse("app.js has not been built", status=404, content_type="text/plain")
    return HttpResponse(path.read_text(), content_type="application/javascript")


@require_GET
def static_css(_request):
    path = STATIC_DIR / "app.css"
    if not path.exists():
        return HttpResponse("", content_type="text/css")
    return HttpResponse(path.read_text(), content_type="text/css")


@require_GET
def health(_request):
    return JsonResponse(
        {
            "ok": True,
            "donations": Donation.objects.count(),
            "skus": Sku.objects.count(),
            "state_rules": StateRule.objects.count(),
            "audit_chain_ok": audit.verify()["ok"],
        }
    )


@require_GET
def overview(_request):
    return JsonResponse(service.overview())


@require_GET
def sample_donation(_request):
    return JsonResponse(service.sample_donation_payload())


@csrf_exempt
@require_http_methods(["GET", "POST"])
def donations(request):
    if request.method == "GET":
        return JsonResponse({"items": _donations_payload(), "count": Donation.objects.count()})
    try:
        donation = service.create_donation(_body(request))
    except service.ServiceError as exc:
        return _service_error(exc)
    return JsonResponse({"donation": _donation_dict(donation)}, status=201)


@csrf_exempt
@require_POST
def donation_screen(request, pk):
    donation = Donation.objects.filter(pk=pk).first()
    if donation is None:
        return _error(404, "not_found", f"no donation {pk}")
    try:
        run, created = service.screen_donation(donation)
    except service.ServiceError as exc:
        return _service_error(exc)
    donation.refresh_from_db()
    return JsonResponse(
        {
            "donation": _donation_dict(donation),
            "created": created,
            "summary": run.summary,
            "screening_id": run.id,
        }
    )


@csrf_exempt
@require_POST
def screen_all(_request):
    result = service.screen_intake()
    return JsonResponse({**result, "items": _donations_payload()})


@csrf_exempt
@require_POST
def recertify_line(request, pk, line_id):
    try:
        body = _body(request)
        line = service.recertify(
            pk,
            line_id,
            str(body.get("pharmacist") or ""),
            str(body.get("role") or ""),
            str(body.get("decision") or ""),
            str(body.get("note") or ""),
        )
    except service.ServiceError as exc:
        return _service_error(exc)
    donation = Donation.objects.filter(pk=line.donation_id).first()
    return JsonResponse({"donation": _donation_dict(donation), "line_id": line.id})


@require_GET
def inventory_expiry(_request):
    return JsonResponse(service.expiry_report())


@require_GET
def skus(request):
    try:
        limit = int(request.GET.get("limit", 25))
        offset = int(request.GET.get("offset", 0))
    except ValueError:
        return _error(400, "bad_paging", "limit and offset must be integers.")
    return JsonResponse(
        service.sku_report(
            search=request.GET.get("search", ""),
            bucket=request.GET.get("bucket", ""),
            limit=limit,
            offset=offset,
        )
    )


@require_GET
def rules_list(_request):
    items = [
        {
            "state": r.state,
            "name": r.name,
            "min_shelf_life_days": r.min_shelf_life_days,
            "accepts_interstate": r.accepts_interstate,
            "controlled_allowed": r.controlled_allowed,
            "cold_chain_carrier_required": r.cold_chain_carrier_required,
            "donor_registration_required": r.donor_registration_required,
            "profile": r.profile,
        }
        for r in StateRule.objects.order_by("state")
    ]
    return JsonResponse({"count": len(items), "rule_version": state_rules.RULE_VERSION, "items": items})


@require_GET
def rule_detail(_request, state):
    try:
        return JsonResponse(service.state_rule_for(state.upper()))
    except service.ServiceError as exc:
        return _service_error(exc)


@csrf_exempt
@require_POST
def rules_evaluate(request):
    try:
        return JsonResponse(service.rule_evaluate(_body(request)))
    except service.ServiceError as exc:
        return _service_error(exc)


@csrf_exempt
@require_POST
def partners_sync(_request):
    return JsonResponse(integrations.sync())


@require_GET
def partners_messages(_request):
    return JsonResponse({"messages": integrations.list_messages(), "count": PartnerMessage.objects.count()})


@require_GET
def audit_list(_request):
    events = [audit.serialize(e) for e in AuditEvent.objects.order_by("id")]
    return JsonResponse({"events": events, "count": len(events)})


@require_GET
def audit_verify(_request):
    return JsonResponse(audit.verify())


@csrf_exempt
@require_POST
def reset_demo(_request):
    service.reset()
    return JsonResponse({"reset": True})
