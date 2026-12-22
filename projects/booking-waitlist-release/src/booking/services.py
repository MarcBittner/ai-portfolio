"""Booking rules. "before" reproduces the old release, defects included, so the two can be compared."""

from django.db import transaction
from django.db.models import Sum

from .models import Booking, ClassSession

RELEASES = ("before", "after")
MAX_ROWS_PER_CLASS = 30


class Refused(Exception):
    pass


def seats_booked(session):
    return session.bookings.filter(status=Booking.BOOKED).aggregate(total=Sum("seats"))["total"] or 0


def clean(data):
    name = str(data.get("name", "")).strip()
    email = str(data.get("email", "")).strip().lower()
    seats = data.get("seats", 1)
    if not name or len(name) > 60:
        raise Refused("Enter a name (60 characters at most).")
    if "@" not in email or len(email) > 120:
        raise Refused("Enter an email address.")
    if type(seats) is not int or not 1 <= seats <= 4:
        raise Refused("Choose 1 to 4 seats.")
    return name, email, seats


@transaction.atomic
def book(release, session_id, data):
    session = ClassSession.objects.get(id=session_id, release=release)
    name, email, seats = clean(data)
    if session.bookings.count() >= MAX_ROWS_PER_CLASS:
        raise Refused("This demo class has too many entries. Press Reset sample data.")

    if release == "before":
        if str(data.get("promo_code", "")).strip():
            raise Refused("That promo code has expired.")
        # The old defect: it counts bookings, not the seats inside them.
        if session.bookings.filter(status=Booking.BOOKED).count() >= session.capacity:
            raise Refused("Sorry, this class is full.")
        return Booking.objects.create(session=session, name=name, email=email, seats=seats)

    if session.bookings.filter(email=email).exclude(status=Booking.CANCELLED).exists():
        raise Refused("That email already has a place or a waitlist spot in this class.")
    fits = seats_booked(session) + seats <= session.capacity
    status = Booking.BOOKED if fits else Booking.WAITLISTED
    return Booking.objects.create(session=session, name=name, email=email, seats=seats, status=status)


def promote(session):
    """Oldest first; a party too big for the free seats keeps its place and the next one is tried."""
    free = session.capacity - seats_booked(session)
    promoted = []
    for waiting in session.bookings.filter(status=Booking.WAITLISTED).order_by("id"):
        if waiting.seats <= free:
            waiting.status = Booking.BOOKED
            waiting.save(update_fields=["status"])
            free -= waiting.seats
            promoted.append(waiting)
    return promoted


@transaction.atomic
def cancel(release, booking_id):
    booking = Booking.objects.select_related("session").get(id=booking_id, session__release=release)
    if booking.status == Booking.CANCELLED:
        raise Refused("That booking is already cancelled.")
    booking.status = Booking.CANCELLED
    booking.save(update_fields=["status"])
    return booking, promote(booking.session) if release == "after" else []
