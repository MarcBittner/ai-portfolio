import json

from django.http import HttpRequest, JsonResponse
from django.views.decorators.http import require_GET, require_POST

from board import ai, allocation, standards
from board.models import Decision

KEEP = 20


def bad(message: str) -> JsonResponse:
    return JsonResponse({"error": message}, status=400)


def body(request: HttpRequest) -> dict:
    try:
        data = json.loads(request.body or b"{}")
    except (ValueError, RecursionError):
        return {}
    return data if isinstance(data, dict) else {}


def saved() -> list[dict]:
    return [{"id": d.id, "reason": d.reason, "on_track": d.on_track, "plan": d.plan,
             "created": d.created.strftime("%d %b %H:%M UTC")} for d in Decision.objects.all()[:KEEP]]


@require_GET
def health(request):
    return JsonResponse({"ok": True, "decisions": Decision.objects.count()})


@require_GET
def board(request):
    plan = allocation.default_plan()
    return JsonResponse({"plan": plan, "forecast": allocation.forecast(plan),
                         "standards": standards.review(standards.CHANGES), "fields": standards.FIELDS,
                         "max_lanes": allocation.MAX_LANES, "decisions": saved()})


@require_POST
def forecast(request):
    try:
        plan = allocation.check_plan(body(request).get("plan"))
    except allocation.BadPlan as e:
        return bad(str(e))
    return JsonResponse(allocation.forecast(plan))


@require_POST
def changes(request):
    """Check a proposed change against the standards and against the work already in flight."""
    try:
        change = standards.check_change(body(request).get("change"))
    except standards.BadChange as e:
        return bad(str(e))
    proposed = {**change, "team": "Your change"}
    before = standards.conflicts(standards.CHANGES)
    after = standards.conflicts([*standards.CHANGES, proposed])
    return JsonResponse({"findings": standards.findings(proposed), "conflicts": [c for c in after if c not in before]})


@require_POST
def note(request):
    try:
        plan = allocation.check_plan(body(request).get("plan"))
    except allocation.BadPlan as e:
        return bad(str(e))
    return JsonResponse(ai.board_note(ai.facts(allocation.forecast(plan), standards.review(standards.CHANGES))))


@require_POST
def decisions(request):
    data = body(request)
    reason = data.get("reason")
    if not isinstance(reason, str) or not reason.strip():
        return bad("write why before recording the decision")
    try:
        plan = allocation.check_plan(data.get("plan"))
    except allocation.BadPlan as e:
        return bad(str(e))
    Decision.objects.create(reason=reason.strip()[:200], plan=plan, on_track=allocation.forecast(plan)["on_track"])
    for old in Decision.objects.all()[KEEP:]:
        old.delete()
    return JsonResponse({"decisions": saved()}, status=201)


@require_POST
def reset(request):
    Decision.objects.all().delete()
    return JsonResponse({"decisions": []})
