from __future__ import annotations

import json
import mimetypes
from functools import wraps

from django.conf import settings
from django.db.models import Count
from django.http import FileResponse, Http404, JsonResponse
from django.views.decorators.http import require_GET, require_POST

from vetrad import evals, service
from vetrad.models import Practice


def api(view):
    @wraps(view)
    def inner(request, *args, **kwargs):
        try:
            return view(request, *args, **kwargs)
        except service.Refused as e:
            return JsonResponse({"error": e.message, "problems": e.problems}, status=e.status)

    # The API carries no cookies or login, so there is no session for a forged request to ride on.
    inner.csrf_exempt = True
    return inner


def _tenant(request) -> str:
    # Demo stand-in for the signed-in user's practice.
    slug = request.headers.get("X-Practice", "")
    if not Practice.objects.filter(slug=slug).exists():
        raise service.Refused("unknown practice", 403)
    return slug


def _body(request) -> dict:
    try:
        data = json.loads(request.body or b"{}")
    except ValueError:
        raise service.Refused("body must be JSON", 400) from None
    if not isinstance(data, dict) or any(not isinstance(v, str) or len(v) > 2000 for v in data.values()):
        raise service.Refused("fields must be short strings", 400)
    return data


def _visitor(request) -> str:
    return request.headers.get("X-Forwarded-For", request.META.get("REMOTE_ADDR", "")).split(",")[0].strip()


@require_GET
def health(request):
    return JsonResponse({"ok": True, "studies": sum(p.n for p in Practice.objects.annotate(n=Count("studies")))})


@require_GET
@api
def practices(request):
    return JsonResponse({"practices": list(Practice.objects.order_by("id").values("slug", "name"))})


@require_GET
@api
def studies(request):
    from vetrad.models import Study

    rows = Study.objects.filter(practice__slug=_tenant(request)).prefetch_related("events")
    return JsonResponse({"studies": [service.view(c) for c in rows]})


@require_POST
@api
def work(request, ref):
    return JsonResponse(service.work(_tenant(request), ref, _visitor(request)))


@require_POST
@api
def check(request, ref):
    problems = service.check_draft(_tenant(request), ref, _body(request).get("message", ""))
    return JsonResponse({"problems": problems})


@require_POST
@api
def approve(request, ref):
    body = _body(request)
    study = service.approve(_tenant(request), ref, body.get("message", ""), body.get("reason", ""))
    return JsonResponse({"study": study})


@require_POST
@api
def reset(request):
    service.seed(_tenant(request))
    return JsonResponse({"ok": True})


@require_GET
def eval_report(request):
    return JsonResponse(evals.run())


@require_GET
def spa(request, path=""):
    root = settings.WEB_DIST.resolve()
    target = (root / (path or "index.html")).resolve()
    if not target.is_relative_to(root) or not target.is_file():
        raise Http404
    return FileResponse(target.open("rb"), content_type=mimetypes.guess_type(target.name)[0])
