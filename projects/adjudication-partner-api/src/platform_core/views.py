from pathlib import Path

from django.db import connection
from django.http import HttpResponse, JsonResponse
from django.views.decorators.http import require_GET, require_POST

from . import migration
from .models import LegacyCase

PAGE = Path(__file__).with_name("index.html").read_text()


@require_GET
def index(_request):
    return HttpResponse(PAGE)


@require_GET
def health(_request):
    with connection.cursor() as cur:
        cur.execute("SHOW server_version")
        version = cur.fetchone()[0]
    return JsonResponse({"status": "ok", "postgres": version, "services": ["django", "flask"]})


@require_GET
def legacy(_request):
    fields = ("node", "case_no", "name_raw", "dob_raw", "category", "status_code", "stay_days", "version")
    sample = [
        r for n in migration.NODES for r in LegacyCase.objects.filter(node=n).order_by("case_no").values(*fields)[:3]
    ]
    return JsonResponse({"total": LegacyCase.objects.count(), "nodes": list(migration.NODES), "sample": sample})


def op(fn):
    return require_POST(lambda _request: JsonResponse(fn()))


def _reset():
    migration.reset()
    return {"reset": True}


OPS = {
    "backfill": migration.backfill,
    "old-system-activity": migration.old_system_activity,
    "catch-up": migration.catch_up,
    "replay": lambda: migration.catch_up(replay=True),
    "adjudicate": migration.adjudicate_batch,
    "race": migration.race,
    "write-back": migration.deliver,
    "resolve-platform": lambda: migration.resolve_conflicts("platform"),
    "resolve-legacy": lambda: migration.resolve_conflicts("legacy"),
    "repair": migration.repair_quarantined,
    "reset": _reset,
}


@require_GET
def verify(_request):
    return JsonResponse(migration.verify())


@require_GET
def query_plan(_request):
    return JsonResponse(migration.query_plan())
