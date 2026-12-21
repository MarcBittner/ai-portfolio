import datetime as dt

from sqlalchemy.orm import Session

from .models import Assignee, Property, Task

PROPERTIES = [
    ("Harbor View Loft", "Charleston", 2), ("Pine Ridge Cabin", "Asheville", 3), ("Sunset Villa", "San Diego", 4),
    ("Maple Street Duplex", "Portland", 2), ("Lakeside Cottage", "Traverse City", 3), ("Desert Bloom Casita", "Tucson", 1),
]
ASSIGNEES = [("Dana R.", "housekeeper"), ("Luis M.", "housekeeper"), ("Priya S.", "inspector"), ("Northwind HVAC", "vendor"), ("Corey T.", "handyman")]
TASKS = [
    ("cleaning", "Turnover clean", "Checkout 11:00, next guest 16:00", "normal"),
    ("inspection", "Post-clean inspection", "Photo checklist, 18 items", "normal"),
    ("maintenance", "Fix dripping kitchen faucet", "Guest reported slow drip", "low"),
    ("restock", "Restock linens and coffee", "Par levels below minimum", "low"),
    ("maintenance", "Hot tub heater not heating", "Water at 82F, guests arrive tomorrow", "urgent"),
    ("guest_request", "Extra towels and a crib", "Request received by message", "normal"),
]


def seed(session: Session) -> None:
    if session.query(Property).count():
        return
    props = [Property(name=n, city=c, bedrooms=b) for n, c, b in PROPERTIES]
    people = [Assignee(name=n, kind=k) for n, k in ASSIGNEES]
    session.add_all(props + people)
    session.flush()
    base = dt.datetime(2026, 12, 21)
    statuses = ["open", "in_progress", "done", "open"]
    for i, prop in enumerate(props):
        for j in range(5):
            typ, title, notes, prio = TASKS[(i + j) % len(TASKS)]
            session.add(Task(property_id=prop.id, assignee_id=people[(i + j) % len(people)].id if (i + j) % 7 else None, type=typ, title=f"{title}", notes=notes, status=statuses[(i * 3 + j) % 4], priority=prio, due=base + dt.timedelta(days=(i + j) % 5)))
    session.commit()
