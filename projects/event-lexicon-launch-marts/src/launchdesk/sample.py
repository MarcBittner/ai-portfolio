"""Invented data for a group-session launch. Release 1 ships four tracking faults; release 2 fixes them."""

import json
import random
from datetime import datetime, timedelta

EMPLOYERS = [("Harborline Logistics", 140), ("Quillon Labs", 110), ("Brightfield Schools", 90), ("Tern & Co", 18)]
PLATFORMS = ("web", "ios", "android")
SESSIONS = ("gs-sleep", "gs-stress", "gs-parenting")
LAUNCH = datetime(2026, 3, 2, 9, 0)
CUTOVER_DAY = 7


def tables(release: int) -> dict[str, list[dict]]:
    rng = random.Random(11)
    members, events, sends, bookings = [], [], [], []
    seq = 0

    def event(name, member, when, props):
        nonlocal seq
        seq += 1
        events.append({"insert_id": f"ev-{seq:05d}", "event_name": name, "member_id": member,
                       "sent_at": when.isoformat(sep=" "), "properties": json.dumps(props)})

    n = 0
    for employer, size in EMPLOYERS:
        for _ in range(size):
            n += 1
            member = f"m-{n:04d}"
            platform = rng.choice(PLATFORMS)
            session = rng.choice(SESSIONS)
            when = LAUNCH + timedelta(days=rng.randrange(14), minutes=rng.randrange(600))
            clicked = rng.random() < 0.35
            members.append({"member_id": member, "employer": employer})
            sends.append({"member_id": member, "campaign": "group-sessions-launch",
                          "sent_at": LAUNCH.isoformat(sep=" "), "clicked": clicked})
            if rng.random() > (0.85 if clicked else 0.45):
                continue
            seen = {"session_id": session, "platform": platform}
            event("group_session_viewed", member, when, seen)
            if rng.random() > 0.55:
                continue
            booking = f"bk-{len(bookings) + 1:04d}"
            booked = when + timedelta(minutes=3)
            bookings.append({"booking_id": booking, "member_id": member, "session_id": session,
                             "booked_at": booked.isoformat(sep=" ")})
            props = {**seen, "booking_id": booking}
            name = "group_session_signed_up"
            faulty = release == 1
            if faulty and platform == "android":
                name = "Group Session SignUp"
            if faulty and platform == "web":
                props["support_reason"] = "free text typed by the member"
            if faulty and platform == "ios" and len(bookings) % 4 == 0:
                props.pop("session_id")
            event(name, member, booked, props)
            if faulty and platform == "ios" and len(bookings) % 3 == 0:
                events.append(dict(events[-1]))
            if rng.random() < 0.7:
                event("group_session_attended", member, booked + timedelta(days=2),
                      {**seen, "booking_id": booking})

    daily: dict[str, int] = {}
    for b in bookings:
        day = b["booked_at"][:10]
        daily[day] = daily.get(day, 0) + 1
    cutover = (LAUNCH + timedelta(days=CUTOVER_DAY)).date().isoformat()
    # The old report stops counting at cutover, which is why it cannot stay.
    old = [{"day": d, "signups": c if d < cutover else 0} for d, c in sorted(daily.items())]
    return {"mixpanel_events": events, "iterable_sends": sends, "bookings": bookings,
            "members": members, "old_signup_report": old}
