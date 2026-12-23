import json

from django.http import HttpResponse, JsonResponse
from django.views.decorators.http import require_GET, require_POST

from . import ask, notes, pipeline, query, seed
from .models import Hole, Note, Rejected, SourceFile


def body(request) -> dict:
    try:
        data = json.loads(request.body or "{}")
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


def state() -> dict:
    return {
        "holes": [{"hole_id": h.hole_id, "prospect": h.prospect, "easting": h.easting, "northing": h.northing}
                  for h in Hole.objects.order_by("hole_id")],
        "files": [{"slug": f.slug, "name": f.name, "sender": f.sender, "loaded": f.loaded, "rows_in": f.rows_in,
                   "mapping": f.mapping, "preview": f.text.splitlines()[:4], "accepted": f.interval_set.count(),
                   "held": [{"id": r.id, "row": r.row, "raw": r.raw, "reason": r.reason}
                            for r in f.rejected.order_by("row")]}
                  for f in SourceFile.objects.order_by("slug")],
    }


@require_GET
def health(request):
    return JsonResponse({"status": "ok", "holes": Hole.objects.count()})


@require_GET
def get_state(request):
    return JsonResponse(state())


@require_POST
def load(request, slug):
    if not SourceFile.objects.filter(slug=slug).exists():
        return JsonResponse({"error": "No such file"}, status=404)
    pipeline.load(slug)
    return JsonResponse(state())


@require_POST
def fix(request, pk):
    if not Rejected.objects.filter(pk=pk).exists():
        return JsonResponse({"error": "That row is no longer held"}, status=404)
    values = body(request).get("values")
    reason = pipeline.fix(pk, values if isinstance(values, dict) else {})
    return JsonResponse({"reason": reason, **state()})


@require_POST
def reset(request):
    seed.reset()
    return JsonResponse(state())


@require_GET
def datakit(request, download=False):
    try:
        spec = query.clean(request.GET)
    except ValueError as error:
        return JsonResponse({"error": str(error)}, status=422)
    if not download:
        return JsonResponse(query.summary(spec))
    response = HttpResponse(query.bundle(spec), content_type="application/zip")
    response["Content-Disposition"] = f'attachment; filename="datakit-{spec["element"]}.zip"'
    return response


@require_POST
def post_ask(request):
    text = str(body(request).get("text", "")).strip()[:300]
    if not text:
        return JsonResponse({"error": "Type a request first"}, status=422)
    return JsonResponse(ask.ask(text, list(seed.PROSPECTS)))


@require_GET
def search(request):
    found = list(Note.objects.select_related("hole").order_by("id"))
    hits = notes.search(request.GET.get("q", "")[:200], [n.text for n in found])
    return JsonResponse({"hits": [{"hole_id": found[i].hole.hole_id, "prospect": found[i].hole.prospect,
                                   "depth_m": found[i].depth_m, "author": found[i].author, "text": found[i].text,
                                   "score": score, "matched": matched} for i, score, matched in hits]})
