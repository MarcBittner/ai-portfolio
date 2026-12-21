import json

from django.http import HttpResponse, JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods, require_POST

from . import jobs, services
from .models import Fact
from .seed import seed


def health(request):
    return HttpResponse("ok")


def _visitor(request) -> str:
    fwd = request.headers.get("cf-connecting-ip") or request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or request.META.get("REMOTE_ADDR", "")


@csrf_exempt
@require_POST
def scan(request):
    job = jobs.enqueue("scan")
    return JsonResponse({"job": job.pk, "status": job.status})


@csrf_exempt
@require_http_methods(["PUT"])
def set_fact(request, fact_id: int):
    try:
        value = str(json.loads(request.body)["value"]).strip()
    except (ValueError, KeyError):
        return JsonResponse({"error": "body must be {\"value\": ...}"}, status=400)
    if not value or len(value) > 40:
        return JsonResponse({"error": "value must be 1-40 characters"}, status=400)
    try:
        fact = Fact.objects.get(pk=fact_id)
    except Fact.DoesNotExist:
        return JsonResponse({"error": "no such fact"}, status=404)
    fact.current_value = value
    fact.save()
    job = jobs.enqueue("scan")
    return JsonResponse({"fact": fact.pk, "value": value, "job": job.pk})


@csrf_exempt
@require_POST
def polish(request, sid: int):
    try:
        s = services.polish(sid, _visitor(request))
    except services.Conflict as exc:
        return JsonResponse({"error": str(exc)}, status=409)
    except services.Suggestion.DoesNotExist:
        return JsonResponse({"error": "no such suggestion"}, status=404)
    return JsonResponse({"id": s.pk, "draft": s.draft, "source": s.draft_source, "label": s.draft_label})


@csrf_exempt
@require_POST
def reset(request):
    seed(reset=True)
    return JsonResponse({"ok": True})
