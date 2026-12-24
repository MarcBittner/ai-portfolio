from django.db import connection
from django.db.models import Count
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_POST

from . import feeds, pipeline
from .models import AuditEntry, Batch, CareGap, Practice


def _overview():
    recent = list(Batch.objects.order_by("-id")[:14])[::-1]
    top = max([b.rows_received for b in recent] + [1])
    live = Batch.objects.filter(status="published").order_by("-id").first()
    held = Batch.objects.filter(status="held").order_by("-id").first()
    return {
        "bars": [{"batch": b, "height": max(4, round(100 * b.rows_received / top))} for b in recent],
        "latest": recent[::-1][:6],
        "live": live,
        "held": held,
    }


@require_GET
def home(request):
    counts = {}
    for row in CareGap.objects.values("patient__practice_id", "measure").annotate(n=Count("id")):
        counts.setdefault(row["patient__practice_id"], {})[row["measure"]] = row["n"]
    practices = [
        {"practice": p, "counts": [counts.get(p.id, {}).get(k, 0) for k in pipeline.MEASURES]}
        for p in Practice.objects.order_by("id")
    ]
    context = _overview() | {
        "scenarios": [(key, label) for key, (label, _) in feeds.FILES.items()],
        "measures": [m["label"] for m in pipeline.MEASURES.values()],
        "practices": practices,
        "audit": AuditEntry.objects.order_by("-id")[:5],
    }
    return render(request, "home.html", context)


@require_POST
def load(request):
    scenario = request.POST.get("scenario", "")
    if scenario not in feeds.FILES:
        return HttpResponse("Unknown file", status=422)
    return redirect("batch", batch_id=pipeline.receive(scenario).id)


@require_GET
def batch(request, batch_id):
    return render(request, "batch.html", {"batch": get_object_or_404(Batch, id=batch_id)})


@require_POST
def resolve(request, batch_id):
    action = request.POST.get("action")
    try:
        if action == "map":
            pipeline.map_code_and_replay(batch_id, request.POST.get("code", ""))
        elif action in ("resend", "ticket"):
            pipeline.close(batch_id, action)
        else:
            return HttpResponse("Unknown action", status=422)
    except Batch.DoesNotExist:
        return HttpResponse("That file is no longer held. Go back and reload.", status=409)
    return redirect("batch", batch_id=batch_id)


@require_GET
def practice(request, practice_id):
    chosen = get_object_or_404(Practice, id=practice_id)
    total = CareGap.objects.filter(patient__practice=chosen).count()
    rows = [(g, pipeline.MEASURES[g.measure]["label"]) for g in pipeline.open_gaps(chosen.id)]
    live = Batch.objects.filter(status="published").order_by("-id").first()
    return render(request, "practice.html", {"practice": chosen, "rows": rows, "total": total, "live": live})


@require_POST
def speed(request):
    return render(request, "speed.html", pipeline.compare_rebuilds())


@require_POST
def reset(request):
    pipeline.reset()
    return redirect("home")


@require_GET
def health(request):
    try:
        with connection.cursor() as cur:
            cur.execute("SELECT count(*) FROM caregap_practice")
            ready = cur.fetchone()[0] > 0
    except Exception:
        ready = False
    return JsonResponse({"ok": ready}, status=200 if ready else 503)


@require_GET
def metrics(request):
    lines = ["# TYPE caregap_batches gauge"]
    by_status = dict(Batch.objects.values_list("status").annotate(Count("id")))
    for status in ("published", "held", "rejected", "waiting"):
        lines.append(f'caregap_batches{{status="{status}"}} {by_status.get(status, 0)}')
    lines.append("# TYPE caregap_open_gaps gauge")
    for measure, count in pipeline.gap_counts().items():
        lines.append(f'caregap_open_gaps{{measure="{measure}"}} {count}')
    last = Batch.objects.filter(sample_history=False).order_by("-id").first()
    if last:
        lines += ["# TYPE caregap_last_load_milliseconds gauge", f"caregap_last_load_milliseconds {last.duration_ms}"]
    return HttpResponse("\n".join(lines) + "\n", content_type="text/plain; version=0.0.4")

