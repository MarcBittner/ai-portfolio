HOMES = [
    {"id": "cedar", "name": "Cedar Loft", "sleeps": 4, "nightly": 180, "clean_hours": 3},
    {"id": "harbor", "name": "Harbor House", "sleeps": 8, "nightly": 340, "clean_hours": 6},
    {"id": "juniper", "name": "Juniper Studio", "sleeps": 2, "nightly": 120, "clean_hours": 2},
    {"id": "mesa", "name": "Mesa Villa", "sleeps": 6, "nightly": 260, "clean_hours": 5},
    {"id": "willow", "name": "Willow Flat", "sleeps": 4, "nightly": 195, "clean_hours": 3},
]
CHANNELS = ["Channel A", "Channel B", "Direct"]


def _e(event_id, channel, ref, version, kind, home="", arrive=0, depart=0, guests=1, arrive_time="16:00", depart_time="11:00"):
    return {"event_id": event_id, "channel": channel, "ref": ref, "version": version, "kind": kind, "home": home, "arrive": arrive,
            "depart": depart, "guests": guests, "arrive_time": arrive_time, "depart_time": depart_time}


# Days of one invented month, in the order the messages reached the desk.
EVENTS = [
    _e("e01", "Channel A", "A-100", 1, "booked", "cedar", 3, 6, 2),
    _e("e02", "Channel B", "B-200", 1, "booked", "harbor", 4, 8, 7, depart_time="12:00"),
    _e("e03", "Direct", "D-300", 1, "booked", "juniper", 3, 5, 2),
    _e("e04", "Channel A", "A-101", 1, "booked", "mesa", 5, 9, 5),
    _e("e05", "Channel B", "B-201", 1, "booked", "cedar", 5, 7, 3),
    _e("e01", "Channel A", "A-100", 1, "booked", "cedar", 3, 6, 2),
    _e("e06", "Direct", "D-301", 2, "changed", "willow", 11, 14, 4),
    _e("e07", "Direct", "D-301", 1, "booked", "willow", 10, 14, 4),
    _e("e08", "Channel A", "A-102", 1, "booked", "harbor", 8, 11, 6, arrive_time="15:00"),
    _e("e09", "Channel B", "B-202", 1, "booked", "juniper", 5, 8, 1),
    _e("e10", "Channel A", "A-103", 1, "booked", "willow", 6, 9, 2),
    _e("e11", "Channel A", "A-103", 2, "cancelled"),
]
