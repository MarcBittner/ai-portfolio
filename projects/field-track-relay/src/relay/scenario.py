"""Invented reports from one forward team."""

BATCHES = [
    [
        ("survey", {"ref": "S-101", "y": 34.5121, "x": -116.4632, "hazard": "Washed-out crossing",
                    "note": "Vehicle route blocked", "blocks_route": True}),
        ("survey", {"ref": "S-102", "y": 34.5208, "x": -116.4491, "hazard": "Loose rock slope",
                    "note": "Passable on foot"}),
        ("idcheck", {"event_id": "C-201", "lat": 34.5032, "lng": -116.4711, "result": "cleared", "lane": "1"}),
        ("idcheck", {"event_id": "C-202", "lat": 34.5071, "lng": -116.4698, "result": "refer", "lane": "2"}),
        ("uas", {"det_id": "D-301", "lat_e7": 345263000, "lon_e7": -1164555000, "confidence": 0.91}),
        ("uas", {"det_id": "D-302", "lat_e7": 345291000, "lon_e7": -1164520000, "confidence": 0.77}),
    ],
    [
        ("survey", {"ref": "S-103", "y": 34.5157, "x": -116.4380, "hazard": "Possible landing zone",
                    "note": "Flat, 40 m clear"}),
        ("idcheck", {"event_id": "C-203", "lat": 34.5052, "lng": -116.4645, "result": "cleared", "lane": "1"}),
        ("uas", {"det_id": "D-303", "lat_e7": 345310000, "lon_e7": -1164488000, "confidence": 0.88}),
    ],
]
