import json
import logging
import re
import time

from django.db.models import Max

from .models import OperationRecord

SUCCESS_TARGET = 99.5
KEEP = 2000
KNOWN = {"Session", "Patients", "Outcomes", "AccessHealth", "LogNight", "CheckIn", "CompleteLesson", "Reset"}
log = logging.getLogger(__name__)


class OperationLog:
    """Records each GraphQL operation so failures that block patients are visible. Stores no health data."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.path != "/graphql" or request.method != "POST":
            return self.get_response(request)
        name = _operation(request.body)
        start = time.perf_counter()
        response = self.get_response(request)
        elapsed = (time.perf_counter() - start) * 1000
        if name not in ("AccessHealth", "Reset"):
            try:
                _record(name, _outcome(response), elapsed)
            except Exception:
                log.exception("operation log write failed")
        return response


def _operation(body: bytes) -> str:
    try:
        name = json.loads(body).get("operationName")
    except (ValueError, AttributeError):
        name = None
    return name if isinstance(name, str) and name in KNOWN and re.fullmatch(r"\w+", name) else "Other"


def _outcome(response) -> str:
    if response.status_code >= 500:
        return "error"
    try:
        errors = json.loads(response.content).get("errors") or []
    except (ValueError, AttributeError):
        return "rejected"
    if not errors:
        return "ok"
    # An error with a path came out of a resolver; without one the request itself was malformed.
    crashed = any(e.get("path") and (e.get("extensions") or {}).get("code") != "REJECTED" for e in errors)
    return "error" if crashed else "rejected"


def _record(name: str, outcome: str, milliseconds: float) -> None:
    row = OperationRecord.objects.create(name=name, outcome=outcome, milliseconds=milliseconds)
    if row.pk % 200 == 0:
        newest = OperationRecord.objects.aggregate(m=Max("pk"))["m"]
        OperationRecord.objects.filter(pk__lte=newest - KEEP).delete()


def summary() -> dict:
    rows: dict[str, list] = {}
    for name, outcome, ms in OperationRecord.objects.values_list("name", "outcome", "milliseconds"):
        rows.setdefault(name, []).append((outcome, ms))
    total = sum(len(v) for v in rows.values())
    failed = sum(o == "error" for v in rows.values() for o, _ in v)
    operations = []
    for name, calls in sorted(rows.items()):
        times = sorted(ms for _, ms in calls)
        operations.append(
            {
                "name": name,
                "calls": len(calls),
                "rejected": sum(o == "rejected" for o, _ in calls),
                "errors": sum(o == "error" for o, _ in calls),
                "p95_ms": round(times[max(0, -(-len(times) * 95 // 100) - 1)], 1),
            }
        )
    success = round(100 * (total - failed) / total, 2) if total else None
    return {"target_percent": SUCCESS_TARGET, "success_percent": success, "operations": operations}
