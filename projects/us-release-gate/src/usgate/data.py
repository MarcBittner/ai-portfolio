"""Made-up platform, sites, people and documents."""

UNIT_PARTS = {"autopilot": "Autopilot", "radio": "Radio firmware", "station": "Ground station"}

SITES = {
    "coast": {
        "name": "Coastal exercise, 3 survey boats",
        "release": {"autopilot": "4.2", "radio": "2.7", "station": "6.1"},
        "units": [
            {"id": "boat-1", "autopilot": "4.2", "radio": "2.7", "station": "6.1"},
            {"id": "boat-2", "autopilot": "4.1", "radio": "2.7", "station": "6.1"},
            {"id": "boat-3", "autopilot": "4.2", "radio": "2.7", "station": "6.1"},
        ],
        "modules": [
            {"id": "us-keys", "name": "US key management", "how": "plugin", "needs": "US-held keys"},
            {"id": "us-map", "name": "US chart formats", "how": "settings", "needs": "Local chart data"},
            {"id": "us-station", "name": "Ground station with US sign-in", "how": "copy", "needs": "Smart-card sign-in"},
        ],
        "flows": [
            {"id": "telemetry", "name": "Exercise telemetry", "from": "Boats", "data": "us-technical", "to": "global", "signed": True},
            {"id": "faults", "name": "Fault counts for Global Engineering", "from": "Ground station", "data": "scrubbed", "to": "global", "signed": True},
            {"id": "updates", "name": "Software updates", "from": "Global build", "data": "software", "to": "us", "signed": False},
        ],
        "requirements": [
            {"id": "US-01", "text": "US technical data stays on US systems", "part": "station", "proof": "Boundary test report", "tested_on": "6.1"},
            {"id": "US-02", "text": "Boat stops safely when the link drops", "part": "autopilot", "proof": "Sea trial record", "tested_on": "4.1"},
            {"id": "US-03", "text": "Radio settings match the site licence", "part": "radio", "proof": "Settings audit", "tested_on": "2.7"},
        ],
        "risks": [
            {"id": "R-7", "text": "Default service password on the ground station", "level": "high"},
            {"id": "R-9", "text": "Debug log keeps positions for 90 days", "level": "medium"},
        ],
    },
    "onprem": {
        "name": "On-premises install, 1 ground station and 2 boats",
        "release": {"autopilot": "4.2", "radio": "2.7", "station": "6.1"},
        "units": [
            {"id": "boat-4", "autopilot": "4.2", "radio": "2.6", "station": "6.1"},
            {"id": "boat-5", "autopilot": "4.2", "radio": "2.7", "station": "6.1"},
        ],
        "modules": [
            {"id": "us-keys", "name": "US key management", "how": "plugin", "needs": "US-held keys"},
            {"id": "us-audit", "name": "Customer audit export", "how": "plugin", "needs": "Customer log format"},
        ],
        "flows": [
            {"id": "support", "name": "Remote support session", "from": "Global support", "data": "us-technical", "to": "global", "signed": True},
            {"id": "updates", "name": "Software updates", "from": "Global build", "data": "software", "to": "us", "signed": True},
        ],
        "requirements": [
            {"id": "US-01", "text": "US technical data stays on US systems", "part": "station", "proof": "Boundary test report", "tested_on": "6.0"},
            {"id": "US-02", "text": "Boat stops safely when the link drops", "part": "autopilot", "proof": "Sea trial record", "tested_on": "4.2"},
        ],
        "risks": [{"id": "R-12", "text": "Station disk is not encrypted", "level": "critical"}],
    },
}
