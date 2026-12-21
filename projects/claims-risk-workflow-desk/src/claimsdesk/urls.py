"""Routes: JSON API under /api, /health, and the exported Next.js front end for everything else."""

from __future__ import annotations

import mimetypes
from pathlib import Path

from django.conf import settings
from django.http import FileResponse, Http404, HttpResponse, JsonResponse
from django.urls import path, re_path

from . import api


def health(_request):
    return JsonResponse({"status": "ok"})


def frontend(_request, path: str = ""):
    root = Path(settings.STATIC_SITE_DIR).resolve()
    target = (root / path).resolve() if path else root / "index.html"
    if not str(target).startswith(str(root)):
        raise Http404
    if target.is_dir():
        target = target / "index.html"
    if not target.is_file():
        if path.startswith("_next/") or "." in Path(path).name:
            raise Http404
        target = root / "index.html"
    if not target.is_file():
        return HttpResponse("front end not built", status=503)
    content_type = mimetypes.guess_type(str(target))[0] or "application/octet-stream"
    return FileResponse(target.open("rb"), content_type=content_type)


urlpatterns = [
    path("health", health),
    path("api/health", health),
    path("api/claims", api.ClaimsView.as_view()),
    path("api/claims/<str:claim_id>", api.ClaimDetailView.as_view()),
    path("api/claims/<str:claim_id>/read-note", api.ReadNoteView.as_view()),
    path("api/claims/<str:claim_id>/decision", api.DecisionView.as_view()),
    path("api/intervention-queue", api.InterventionQueueView.as_view()),
    path("api/integrations/claim-feed", api.IntegrationView.as_view()),
    path("api/jobs", api.JobsView.as_view()),
    path("api/jobs/<str:job_id>", api.JobDetailView.as_view()),
    path("api/audit", api.AuditView.as_view()),
    path("api/eval", api.EvalView.as_view()),
    re_path(r"^(?P<path>.*)$", frontend),
]
