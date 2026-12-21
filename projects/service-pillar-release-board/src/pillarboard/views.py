import json

from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST

from . import seed, services
from .models import Booking, Message, Payment, Slot


def _body(request):
    try:
        data = json.loads(request.body or b"{}")
    except ValueError:
        return None
    return data if isinstance(data, dict) else None


@require_GET
def health(request):
    return JsonResponse({"ok": True})


@require_GET
def index(request):
    return render(request, "index.html")


@require_GET
def state(request):
    bookings = Booking.objects.select_related("pro").order_by("-id")[:8]
    return JsonResponse({
        "bookings": [{"id": b.id, "customer": b.customer, "hour": b.hour, "status": b.status, "why": b.why} for b in bookings],
        "payments": Payment.objects.count(),
        "free_slots": Slot.objects.filter(taken=False).count(),
        "messages": [{"to": m.to, "body": m.body} for m in Message.objects.order_by("-id")[:6]],
    })


@csrf_exempt
@require_POST
def book(request):
    d = _body(request)
    try:
        customer, zip3, hour, key = str(d["customer"])[:60], str(d["zip3"])[:3], int(d["hour"]), str(d["idem_key"])[:64]
    except (TypeError, KeyError, ValueError):
        return JsonResponse({"ok": False, "error": "need customer, zip3, hour, idem_key"}, status=400)
    if not customer or not key or not 7 <= hour <= 18:
        return JsonResponse({"ok": False, "error": "hour must be 7-18 and customer and idem_key set"}, status=400)
    b, replay = services.book(customer, zip3, hour, key)
    return JsonResponse({"ok": True, "status": b.status, "why": b.why, "replay": replay, "booking": b.id}, status=200 if replay else 201)


@require_GET
def gate(request):
    return JsonResponse({"pillars": services.gate_all()})


@require_GET
def plan(request):
    return JsonResponse(services.plan())


@csrf_exempt
@require_POST
def move(request):
    d = _body(request)
    try:
        item, stage = int(d["id"]), str(d["stage"])
    except (TypeError, KeyError, ValueError):
        return JsonResponse({"ok": False, "error": "need id and stage"}, status=400)
    out, code = services.move(item, stage)
    return JsonResponse(out, status=code)


@csrf_exempt
@require_POST
def reset(request):
    seed.run(force=True)
    return JsonResponse({"ok": True})
