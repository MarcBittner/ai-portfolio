"""Invented support tickets from developers building apps on the drilling data API."""
from .mockapi import API_KEY, ROWS, STEP, T0

GOOD = f"API-Key {API_KEY}"
BASE = "/api/v1/data/wits"
END = T0 + (ROWS - 1) * STEP

TICKETS = [
    {"id": "T-201", "from": "Rig dashboard team", "subject": "My query returns an empty list",
     "message": "I ask for the last ten minutes of data. The status is 200 but there are no records.",
     "url": f"{BASE}?well_id=W-1001&start_time={(END - 590) * 1000}&end_time={END * 1000}",
     "auth": GOOD, "goal": "all"},
    {"id": "T-202", "from": "Reporting app", "subject": "401 on every call",
     "message": "The key was issued today and every request says not authorised.",
     "url": f"{BASE}?well_id=W-1002&limit=5", "auth": f"Bearer {API_KEY}", "goal": "rows"},
    {"id": "T-203", "from": "Depth tracker", "subject": "My app shows an old bit depth",
     "message": "I take the first record as the current depth, but it is far behind the rig.",
     "url": f"{BASE}?well_id=W-1001&limit=1", "auth": GOOD, "goal": "latest"},
    {"id": "T-204", "from": "Vibration study", "subject": "422 unknown field",
     "message": "I only need time, weight on bit and pump pressure.",
     "url": f"{BASE}?well_id=W-1003&fields=timestamp,wob,spp&limit=20", "auth": GOOD, "goal": "rows"},
    {"id": "T-205", "from": "End of section report", "subject": "I only get 100 rows",
     "message": "I need every reading for the well and the export stops at 100.",
     "url": f"{BASE}?well_id=W-1002", "auth": GOOD, "goal": "all"},
    {"id": "T-206", "from": "New developer", "subject": "400 when I pick a well",
     "message": "I pass the well like the field guide on my desk says and get a 400.",
     "url": f"{BASE}?wellId=W-1003&limit=10", "auth": GOOD, "goal": "rows"},
]
