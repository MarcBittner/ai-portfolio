import re

PROJECTS = {
    "hall-2-800vdc": {
        "title": "Hall 2, 800 VDC rack power", "customer": "Hyperscaler", "standard": "hyperscaler", "site": "Phoenix, AZ",
        "items": [
            ("g-101", "PB1-RK-A01", 120, 140), ("g-102", "pb1_rk_a02", 120, 150), ("g-103", "PB1-RK-A03 ", 120, 165),
            ("g-104", "PB1-RK-B01", 240, 210), ("g-105", "PB1-CL-C01", 380, 260), ("g-106", "Rack Feeder 7", 120, 190),
            ("g-107", "PB1-RK-B02", 450, 300), ("g-108", "PB1-UP-D01", 90, 95),
        ],
    },
    "substation-b-480v": {
        "title": "Substation B, 480 V distribution", "customer": "EPC", "standard": "epc", "site": "Columbus, OH",
        "items": [
            ("g-201", "MCC-101-FD01", 220, 120), ("g-202", "mcc_102_fd02", 310, 180), ("g-203", "MCC-103-FD03", 150, 90),
            ("g-204", "MCC-104-FD04", 650, 240), ("g-205", "pump skid 5", 75, 310), ("g-206", "MCC-106-FD06", 410, 205),
            ("g-207", "mcc 107 fd07", 95, 130),
        ],
    },
    "campus-pad-380vdc": {
        "title": "Campus pad 3, 380 VDC distribution", "customer": "Developer", "standard": "developer", "site": "Reno, NV",
        "items": [
            ("g-301", "B1-PDU-01", 60, 110), ("g-302", "b1_pdu_02", 60, 125), ("g-303", "B1-PDU-03", 90, None),
            ("g-304", "B1-PDU-04", 150, 170), ("g-305", "B1-PDU-05 ", 150, 190), ("g-306", "feeder 6", 45, 60),
        ],
    },
}


def export(pid: str) -> list[dict]:
    return [{"guid": g, "tag": t, "kw": kw, "length_ft": ln, "level": "L1", "system": "power"}
            for g, t, kw, ln in PROJECTS[pid]["items"]]


def normalise(tag: str) -> str:
    return re.sub(r"[_\s]+", "-", tag.strip()).upper()


def classify(tag: str, pattern: str) -> tuple[str, str | None]:
    rx = re.compile(pattern)
    if rx.match(tag):
        return "ok", tag
    n = normalise(tag)
    if rx.match(n):
        return "rename", n
    return "unmatched", None
