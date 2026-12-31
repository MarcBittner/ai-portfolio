"""Pre-release checks for a mission plan. Distances in km, heights in metres above the launch point."""
import hashlib
import json
import math

HOME = (1.2, 1.2)
SIZE = 10.0
CEILING_M = 300
CLEARANCE_M = 60
LINK_KM = 8.0
RESERVE = 0.25
APPROVED_FIRMWARE = "4.2"
RESTRICTED = [(4.2, 3.6), (6.4, 3.6), (6.4, 5.8), (4.2, 5.8)]
HILLS = [{"x": 3.0, "y": 7.0, "r": 1.3, "h": 170}, {"x": 7.6, "y": 2.4, "r": 1.0, "h": 110}]
AIRCRAFT = {
    "KT-1": {"battery": 100, "endurance_min": 40, "speed_ms": 18, "firmware": "4.2"},
    "KT-2": {"battery": 55, "endurance_min": 40, "speed_ms": 18, "firmware": "4.2"},
    "KT-3": {"battery": 100, "endurance_min": 40, "speed_ms": 18, "firmware": "4.0"},
}


def terrain(x, y):
    top = 0.0
    for h in HILLS:
        d = math.hypot(x - h["x"], y - h["y"])
        if d < h["r"]:
            top = max(top, h["h"] * (1 - d / h["r"]))
    return top


def _route(waypoints):
    start = {"x": HOME[0], "y": HOME[1], "alt": None}
    points = [start, *waypoints, start]
    for i in range(len(points) - 1):
        yield i, points[i], points[i + 1]


def _samples(a, b):
    n = max(2, int(math.hypot(b["x"] - a["x"], b["y"] - a["y"]) / 0.05))
    for i in range(n + 1):
        t = i / n
        x = a["x"] + (b["x"] - a["x"]) * t
        y = a["y"] + (b["y"] - a["y"]) * t
        alt_a = a["alt"] if a["alt"] is not None else b["alt"]
        alt_b = b["alt"] if b["alt"] is not None else a["alt"]
        yield x, y, alt_a + (alt_b - alt_a) * t, t


def _inside(x, y):
    xs = [p[0] for p in RESTRICTED]
    ys = [p[1] for p in RESTRICTED]
    return min(xs) <= x <= max(xs) and min(ys) <= y <= max(ys)


def _leg(i, count):
    if i == 0:
        return "launch to point 1"
    if i == count:
        return f"point {count} back to launch"
    return f"point {i} to point {i + 1}"


def check(aircraft_id, waypoints):
    craft = AIRCRAFT[aircraft_id]
    count = len(waypoints)
    out = []

    def add(key, title, ok, detail):
        out.append({"key": key, "title": title, "ok": ok, "detail": detail})

    add("firmware", "Approved flight firmware", craft["firmware"] == APPROVED_FIRMWARE,
        f"{aircraft_id} runs {craft['firmware']}, approved is {APPROVED_FIRMWARE}")
    if not count:
        add("route", "Route has points", False, "Tap the map to add the first point")
        return {"checks": out, "distance_km": 0, "minutes": 0, "battery_left": craft["battery"], "ok": False}

    area, low, far, distance = [], [], 0.0, 0.0
    for i, a, b in _route(waypoints):
        distance += math.hypot(b["x"] - a["x"], b["y"] - a["y"])
        hit = False
        worst = None
        for x, y, alt, t in _samples(a, b):
            hit = hit or _inside(x, y)
            far = max(far, math.hypot(x - HOME[0], y - HOME[1]))
            # climb-out and landing next to the launch point are exempt
            if math.hypot(x - HOME[0], y - HOME[1]) > 0.3:
                gap = alt - terrain(x, y)
                worst = gap if worst is None else min(worst, gap)
        if hit:
            area.append(_leg(i, count))
        if worst is not None and worst < CLEARANCE_M:
            place = "inside the hill" if worst < 0 else "above ground"
            low.append(f"{_leg(i, count)} ({abs(worst):.0f} m {place})")

    add("area", "Clear of the restricted area", not area,
        "Crosses restricted area: " + ", ".join(area) if area else "No leg enters it")
    add("terrain", f"At least {CLEARANCE_M} m over terrain", not low,
        "Too low: " + ", ".join(low) if low else "Every leg clears the ground")
    high = [str(i + 1) for i, w in enumerate(waypoints) if w["alt"] > CEILING_M]
    add("ceiling", f"Under the {CEILING_M} m range ceiling", not high,
        "Above ceiling: point " + ", ".join(high) if high else "Every point is under it")
    add("link", f"Within {LINK_KM:.0f} km radio link", far <= LINK_KM, f"Farthest point of the route is {far:.1f} km out")
    minutes = distance * 1000 / craft["speed_ms"] / 60
    left = craft["battery"] - 100 * minutes / craft["endurance_min"]
    add("battery", f"Lands with {RESERVE:.0%} battery or more", left >= RESERVE * 100,
        f"{minutes:.0f} min of flight, lands with {left:.0f}%")
    return {"checks": out, "distance_km": round(distance, 1), "minutes": round(minutes),
            "battery_left": round(left), "ok": all(c["ok"] for c in out)}


def digest(aircraft_id, waypoints):
    body = json.dumps([aircraft_id, waypoints], sort_keys=True)
    return hashlib.sha256(body.encode()).hexdigest()[:10]
