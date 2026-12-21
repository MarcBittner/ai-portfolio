"""Routes: JSON API under /api/v1/, /health, and the built React app for everything else."""

from __future__ import annotations

import mimetypes
from pathlib import Path

from django.conf import settings
from django.http import FileResponse, Http404, HttpResponse
from django.urls import path, re_path

from . import views


def frontend(_request, path: str = ""):
    root = Path(settings.WEB_DIST).resolve()
    target = (root / path).resolve() if path else root / "index.html"
    if not str(target).startswith(str(root)):
        raise Http404
    if target.is_dir():
        target = target / "index.html"
    if not target.is_file():
        if "." in Path(path).name and not path.endswith(".html"):
            raise Http404
        target = root / "index.html"
    if not target.is_file():
        return HttpResponse("front end not built (run npm run build in web/)", status=503)
    content_type = mimetypes.guess_type(str(target))[0] or "application/octet-stream"
    return FileResponse(target.open("rb"), content_type=content_type)


urlpatterns = [
    path("health", views.health),
    path("api/health", views.health),
    path("api/v1/meta", views.MetaView.as_view()),
    path("api/v1/members", views.MembersView.as_view()),
    path("api/v1/members/<str:employee_id>/eligibility", views.EligibilityView.as_view()),
    path("api/v1/enrollment", views.EnrollmentView.as_view()),
    path("api/v1/enrollment/elect", views.ElectionView.as_view()),
    path("api/v1/matters", views.MattersView.as_view()),
    path("api/v1/matters/<str:code>", views.MatterDetailView.as_view()),
    path("api/v1/matters/<str:code>/retry", views.MatterRetryView.as_view()),
    path("api/v1/integrations/events", views.IntegrationEventsView.as_view()),
    path("api/v1/integrations/employer-feed", views.EmployerFeedView.as_view()),
    path("api/v1/integrations/employer-feed/simulate", views.EmployerFeedSimulateView.as_view()),
    path("api/v1/integrations/webhooks", views.WebhooksView.as_view()),
    path("api/v1/assist/coverage", views.AssistView.as_view()),
    path("api/v1/standards", views.StandardsView.as_view()),
    path("api/v1/audit", views.AuditView.as_view()),
    path("api/v1/demo/reset", views.ResetView.as_view()),
    re_path(r"^(?P<path>.*)$", frontend),
]
