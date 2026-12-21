"""Deterministic stand-in for a flight-status feed (the shape of Duffel/Amadeus/airport webhooks)."""

EVENTS = [
    {"event_id": "evt-1001", "flight": "UA 1182", "kind": "delay", "new_depart": "2027-03-03T10:45",
     "new_arrive": "2027-03-03T16:40"},
    {"event_id": "evt-1002", "flight": "AC 0734", "kind": "cancel"},
    {"event_id": "evt-1003", "flight": "DL 0455", "kind": "gate", "note": "Gate B22"},
    {"event_id": "evt-1004", "flight": "XX 9999", "kind": "delay", "new_depart": "2027-03-05T08:00",
     "new_arrive": "2027-03-05T10:00"},
]

MANIFEST = {
    "UA 1182": {"passengers": 2, "depart": "2027-03-03T10:45"},
    "AA 2214": {"passengers": 1, "depart": "2027-03-03T11:40"},
    "AC 0734": {"passengers": 1, "depart": "2027-03-06T10:00"},
    "DL 0455": {"passengers": 2, "depart": "2027-03-10T14:20"},
}
