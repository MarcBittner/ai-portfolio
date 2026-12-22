from django.db import transaction

from .models import Booking, ClassSession
from .services import RELEASES

# (title, when, coach, capacity, [(name, seats, status)])
CLASSES = [
    ("Cold plunge intro", "Tue 7:00", "Noor", 4, [("Ines", 1, "booked"), ("Tomas", 1, "booked"), ("Wren", 1, "booked"), ("Bo", 1, "booked")]),
    ("Sunrise breathwork", "Wed 6:30", "Mateo", 8, [("Priya", 2, "booked"), ("Jonah", 2, "booked"), ("Sana", 1, "booked"), ("Luca", 2, "booked")]),
    ("Evening yin yoga", "Thu 18:00", "Ada", 6, [("Hana", 2, "booked"), ("Owen", 2, "booked"), ("Zuri", 2, "booked"), ("Milo", 1, "waitlisted")]),
    ("Mobility basics", "Sat 10:00", "Kofi", 10, [("Elif", 1, "booked"), ("Dario", 2, "booked")]),
]


@transaction.atomic
def reset():
    ClassSession.objects.all().delete()
    for release in RELEASES:
        for title, when, coach, capacity, people in CLASSES:
            session = ClassSession.objects.create(release=release, title=title, when=when, coach=coach, capacity=capacity)
            for name, seats, status in people:
                if release == "before" and status != "booked":
                    continue
                Booking.objects.create(
                    session=session, name=name, email=f"{name.lower()}@example.com", seats=seats, status=status
                )
