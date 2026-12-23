import json
import mimetypes
import re

from django.conf import settings
from django.db import connection
from django.db.models import Count, Sum
from django.http import FileResponse, HttpResponse, JsonResponse
from django.utils._os import safe_join
from django.views.decorators.http import require_GET, require_POST

from . import seed, services
from .models import Application, Funding

# Public demo with shared data: cap the table so visitors cannot fill the disk.
MAX_APPLICATIONS = 500
MONEY = {"price_cents": (500, 500_000), "down_cents": (0, 500_000),
         "income_cents": (500, 100_000), "debt_cents": (0, 100_000)}


def parse_deal(body: dict) -> dict:
    deal = {}
    for name in ("dealer", "buyer", "brand"):
        value = str(body.get(name) or "").strip()
        if not re.fullmatch(r"[A-Za-z][A-Za-z .'-]{1,39}", value):
            raise services.Rejected(f"{name.title()} must be 2 to 40 letters.", 400)
        deal[name] = value
    if deal["brand"] not in seed.BRANDS:
        raise services.Rejected("Unknown brand.", 400)
    deal["unit_type"] = seed.BRANDS[deal["brand"]]
    ranges = {**{k: (lo * 100, hi * 100) for k, (lo, hi) in MONEY.items()},
              "score": (300, 850), "term": (12, 180)}
    for name, (lo, hi) in ranges.items():
        value = body.get(name)
        if type(value) is not int or not lo <= value <= hi:
            label = name.replace("_cents", "").replace("_", " ")
            scale = 100 if name.endswith("_cents") else 1
            limits = f"{lo // scale:,} and {hi // scale:,}"
            raise services.Rejected(f"{label.title()} must be between {limits}.", 400)
        deal[name] = value
    if deal["down_cents"] >= deal["price_cents"]:
        raise services.Rejected("Down payment must be less than the price.", 400)
    return deal


def summary(app: Application) -> dict:
    return {
        "id": app.id, "dealer": app.dealer, "buyer": app.buyer, "brand": app.brand,
        "unit_type": app.unit_type, "status": app.status, "price_cents": app.price_cents,
        "decision_ms": app.decision_ms,
    }


def detail(app_id: int) -> dict:
    app = (Application.objects.prefetch_related("stipulations", "events")
           .filter(pk=app_id).first())
    if app is None:
        raise services.Rejected("No such application.", 404)
    return {
        **summary(app),
        "down_cents": app.down_cents, "score": app.score, "offers": app.offers, "chosen": app.chosen,
        "stipulations": [{"id": s.id, "name": s.name, "received": s.received}
                         for s in app.stipulations.all()],
        "events": [e.text for e in app.events.all()],
        "fundings": Funding.objects.filter(application=app).count(),
    }


def api(view):
    def wrapped(request, *args, **kwargs):
        try:
            return view(request, *args, **kwargs)
        except services.Rejected as error:
            return JsonResponse({"error": str(error)}, status=error.status)

    return wrapped


def read_body(request) -> dict:
    try:
        body = json.loads(request.body or b"{}")
    except ValueError:
        raise services.Rejected("Body must be JSON.", 400) from None
    if not isinstance(body, dict):
        raise services.Rejected("Body must be a JSON object.", 400)
    return body


@require_GET
def health(request):
    with connection.cursor() as cursor:
        cursor.execute("SELECT 1")
    return JsonResponse({"status": "ok"})


@require_GET
def board(request):
    status = request.GET.get("status")
    queue = Application.objects.order_by("-id")
    if status:
        queue = queue.filter(status=status)
    counts = dict(Application.objects.values_list("status").annotate(n=Count("id")))
    funded = Funding.objects.aggregate(total=Sum("amount_cents"))["total"] or 0
    return JsonResponse({
        "applications": [summary(a) for a in queue.defer("offers", "chosen")[:50]],
        "counts": counts, "funded_cents": funded,
    })


@require_POST
@api
def applications(request):
    key = request.headers.get("Idempotency-Key", "")
    if not re.fullmatch(r"[A-Za-z0-9-]{8,64}", key):
        raise services.Rejected("Send an Idempotency-Key header of 8 to 64 characters.", 400)
    deal = parse_deal(read_body(request))
    if Application.objects.count() >= MAX_APPLICATIONS:
        raise services.Rejected("The demo is full. Press Reset sample data.", 429)
    app, created = services.submit(key, deal)
    return JsonResponse({**detail(app.id), "created": created}, status=201 if created else 200)


@require_GET
@api
def application(request, app_id):
    return JsonResponse(detail(app_id))


@require_POST
@api
def choose(request, app_id):
    program_id = read_body(request).get("program_id")
    if type(program_id) is not int:
        raise services.Rejected("program_id is required.", 400)
    services.choose(app_id, program_id)
    return JsonResponse(detail(app_id))


@require_POST
@api
def receive(request, app_id, stipulation_id):
    services.receive(app_id, stipulation_id)
    return JsonResponse(detail(app_id))


@require_POST
@api
def fund(request, app_id):
    _, funded_now = services.fund(app_id)
    return JsonResponse({**detail(app_id), "funded_now": funded_now})


@require_POST
def reset(request):
    seed.reset()
    return JsonResponse({"status": "ok"})


@require_GET
def web(request, path=""):
    try:
        file = safe_join(settings.WEB_DIST, path or "index.html")
        handle = open(file, "rb")
    except (ValueError, OSError):
        return HttpResponse("Not found", status=404)
    return FileResponse(handle, content_type=mimetypes.guess_type(file)[0])
