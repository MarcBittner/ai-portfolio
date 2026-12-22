"""Automated checks on a parsed drawing. Thresholds are illustrative, not a statement of any code.

Some rules are deliberately blunt, as real checkers are, so the reviewer has false alarms to catch.
"""

from collections import deque

from .tasks import OUT, Solution, Task

MIN_AREA_M2 = {"Living": 13.5, "Bedroom": 7.0, "Bathroom": 2.5, "Storage": 1.5}
DOOR_MIN = 800
DOOR_MIN_BARRIER_FREE = 860
TURN_MM = 1500
GLASS_RATIO = {"Living": 0.10, "Bedroom": 0.05}


def kind(name: str) -> str:
    return name.split(" ")[0]


def area(room) -> float:
    return room[3] * room[4] / 1e6


def reachable(sol: Solution, without: str = "") -> set:
    links = {}
    for d in sol.doors:
        links.setdefault(d.a, []).append(d.b)
        links.setdefault(d.b, []).append(d.a)
    seen, queue = {OUT}, deque([OUT])
    while queue:
        for nxt in links.get(queue.popleft(), []):
            if nxt not in seen and nxt != without:
                seen.add(nxt)
                queue.append(nxt)
    return seen


def run_checks(sol: Solution, task: Task) -> list:
    found = []

    def add(rule, element, message):
        found.append({"id": f"{rule}:{element}", "rule": rule, "element": element, "message": message})

    names = [r[0] for r in sol.rooms]
    for need in task.required:
        if need not in names:
            add("missing-room", need, f"Required room {need} is not on the drawing.")
    for i, (n, x, y, w, d) in enumerate(sol.rooms):
        for m, x2, y2, w2, d2 in sol.rooms[i + 1:]:
            if x < x2 + w2 and x2 < x + w and y < y2 + d2 and y2 < y + d:
                add("overlap", f"{n} / {m}", f"{n} and {m} occupy the same floor area.")
    for room in sol.rooms:
        name, _, _, w, d = room
        minimum = MIN_AREA_M2.get(kind(name))
        if minimum and area(room) < minimum:
            add("room-area", name, f"{name} is {area(room):.1f} m2; the check expects {minimum} m2.")
        if task.barrier_free and min(w, d) < TURN_MM:
            add("turning-space", name,
                f"{name} is {min(w, d)} mm across; a {TURN_MM} mm turning circle does not fit.")
        glass = sum(win.width * win.height for win in sol.windows if win.room == name) / 1e6
        ratio = GLASS_RATIO.get(kind(name), 0)
        if not glass:
            add("no-window", name, f"{name} has no window.")
        elif glass < area(room) * ratio:
            add("daylight", name,
                f"{name} has {glass:.2f} m2 of glass; the check expects {area(room) * ratio:.2f} m2.")
    need = DOOR_MIN_BARRIER_FREE if task.barrier_free else DOOR_MIN
    for door in sol.doors:
        if door.width < need:
            add("door-width", f"{door.a} to {door.b}",
                f"Door {door.a} to {door.b} is {door.width} mm; the check expects {need} mm.")
    seen = reachable(sol)
    for name in names:
        if name not in seen:
            add("unreachable", name, f"No door path leads from outside to {name}.")
    for bed in (n for n in names if kind(n) == "Bedroom"):
        blocked = set(names) - reachable(sol, without=bed) - {bed}
        for other in sorted(b for b in blocked if kind(b) == "Bedroom"):
            add("through-bedroom", other, f"{other} can only be reached by walking through {bed}.")
    return found
