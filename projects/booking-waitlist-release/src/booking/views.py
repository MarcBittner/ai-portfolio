import json

from django.core.exceptions import ObjectDoesNotExist
from django.http import FileResponse, HttpResponse, JsonResponse
from django.views.decorators.http import require_GET, require_POST

from . import seed, services
from .models import Booking, ClassSession
from .settings import WEB_DIR


def serialise(session):
    rows, position = [], 0
    for b in session.bookings.all():
        if b.status == Booking.CANCELLED:
            continue
        if b.status == Booking.WAITLISTED:
            position += 1
        rows.append(
            {"id": b.id, "name": b.name, "seats": b.seats, "status": b.status,
             "position": position if b.status == Booking.WAITLISTED else None}
        )
    return {
        "id": session.id, "title": session.title, "when": session.when, "coach": session.coach,
        "capacity": session.capacity, "seats_booked": services.seats_booked(session), "bookings": rows,
    }


def error(message, status):
    return JsonResponse({"error": message}, status=status)


def body(request):
    # Requiring a JSON content type forces a CORS preflight, so another site's form cannot post here.
    if request.content_type != "application/json":
        raise services.Refused("Send JSON.")
    try:
        data = json.loads(request.body or b"{}")
    except ValueError:
        data = None
    if not isinstance(data, dict):
        raise services.Refused("Send a JSON object.")
    return data


def api(handler):
    def view(request, release=None, **kwargs):
        if release is not None and release not in services.RELEASES:
            return error("Unknown release.", 404)
        try:
            return handler(request, release, **kwargs)
        except services.Refused as refused:
            return error(str(refused), 409)
        except ObjectDoesNotExist:
            return error("Not found. The sample data may have been reset; reload the page.", 404)

    return view


@require_GET
@api
def sessions(request, release):
    found = ClassSession.objects.filter(release=release).prefetch_related("bookings")
    return JsonResponse({"sessions": [serialise(s) for s in found]})


@require_POST
@api
def create_booking(request, release, session_id):
    booking = services.book(release, session_id, body(request))
    return JsonResponse({"name": booking.name, "status": booking.status}, status=201)


@require_POST
@api
def cancel_booking(request, release, booking_id):
    body(request)
    booking, promoted = services.cancel(release, booking_id)
    return JsonResponse({"cancelled": booking.name, "promoted": [p.name for p in promoted]})


@require_POST
@api
def reset(request, release):
    body(request)
    seed.reset()
    return JsonResponse({"ok": True})


@require_GET
def health(request):
    return JsonResponse({"status": "ok", "classes": ClassSession.objects.count()})


@require_GET
def index(request):
    page = WEB_DIR / "index.html"
    if not page.is_file():
        return HttpResponse("Front end not built. Run npm run build in web/.", status=503)
    return FileResponse(page.open("rb"), content_type="text/html")
