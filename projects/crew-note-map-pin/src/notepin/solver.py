"""Decides which asset a crew note means, or says why it will not decide.

Each fact in the note is a clause. A clause gives every asset a slack in metres: how far inside (positive) or
outside (negative) the clause it lies. The shaded areas on the map are the same functions run over a grid of points.
"""

import base64
import math
from itertools import chain, combinations

import numpy as np

from .geo import COMPASS, OnLine, cone, word_for
from .network import ON_ROAD, Network
from .shapes import Anchor, Answer, Clause, Fix, Reading, Settings

FAR = 1e6
HALF_CONE = 60.0
ACROSS = 400.0
LEAST_DISTANCE = 30.0
# A phone reports the radius that holds 68% of its errors. 95% of a round normal error lies within 1.62 times that.
TO_95 = math.sqrt(math.log(0.05) / math.log(0.32))
STILL_S = 60.0
DRIVE_MS = 8.0
PHONE_USELESS = 1500.0
ANY_AREA = {"phone", "distance", "direction", "road", "bank", "near"}


def phone_radius(fix: Fix, s: Settings) -> float:
    return TO_95 * fix.accuracy + s.standoff + DRIVE_MS * max(0.0, fix.age - STILL_S)


def _offsets(net: Network, anchor: Anchor, pts: np.ndarray, phone, assets: bool):
    """Yields (offset from the anchor, asset number of the anchor or None) for each thing the anchor may be."""
    if anchor.phone:
        if phone is not None:
            yield pts - phone, None
    elif anchor.line:
        yield pts - net.on(anchor.line, pts).spot, None
    else:
        for asset_id in anchor.ids:
            i = net.index(asset_id)
            yield pts - net.xy[i], i if assets else None


def _best(parts, n: int) -> np.ndarray:
    parts = list(parts)
    return np.max(parts, axis=0) if parts else np.full(n, -FAR)


def _not_itself(slack: np.ndarray, i: int | None) -> np.ndarray:
    if i is not None:
        slack = slack.copy()
        slack[i] = -FAR
    return slack


def _along(net: Network, c: Clause, pts: np.ndarray, phone, assets: bool):
    """Distance along the anchor's stream, positive in the direction the note names."""
    sign = 1 if c.way == "downstream" else -1
    spots = [(net.xy[net.index(a)], net.index(a)) for a in c.anchor.ids]
    if c.anchor.phone and phone is not None:
        spots.append((phone, None))
    for xy, i in spots:
        here = xy.reshape(1, 2)
        water = min(net.waters, key=lambda w: OnLine(here, net.lines[w]).distance[0], default=None)
        if water is None:
            continue
        on = net.on(water, pts)
        yield sign * (on.along - OnLine(here, net.lines[water]).along[0]), ACROSS - on.distance, i if assets else None


def allowed(c: Clause, s: Settings, blur: float = 0.0) -> float:
    return max(LEAST_DISTANCE, c.metres * s.distance_pct / 100) + blur


def _blur(c: Clause, s: Settings, fix: Fix | None) -> float:
    """The phone is a blurred starting point, so what is measured from it is blurred as much."""
    return phone_radius(fix, s) - s.standoff if c.anchor and c.anchor.phone and fix else 0.0


def slack(net: Network, c: Clause, s: Settings, pts: np.ndarray, phone=None, fix: Fix | None = None,
          assets: bool = True) -> np.ndarray:
    n = len(pts)
    blur = _blur(c, s, fix)
    stream = c.way in ("upstream", "downstream")
    if c.kind == "phone":
        return phone_radius(fix, s) - np.hypot(*(pts - phone).T)
    if c.kind == "road":
        return ON_ROAD - net.on(c.line, pts).distance
    if c.kind == "bank":
        on = net.on(c.line, pts)
        if c.side in ("left", "right"):
            return on.left if c.side == "left" else -on.left
        angle = math.radians(COMPASS[c.side])
        off = pts - on.spot
        return off[:, 0] * math.sin(angle) + off[:, 1] * math.cos(angle)
    if c.kind == "near":
        return _best((_not_itself(c.metres - np.hypot(*o.T), i) for o, i in _offsets(net, c.anchor, pts, phone, assets)), n)
    if c.kind == "distance":
        room = allowed(c, s, blur)
        if stream:
            return _best((_not_itself(np.minimum(room - np.abs(d - c.metres), across), i)
                          for d, across, i in _along(net, c, pts, phone, assets)), n)
        return _best((_not_itself(room - np.abs(np.hypot(*o.T) - c.metres), i)
                      for o, i in _offsets(net, c.anchor, pts, phone, assets)), n)
    if c.kind == "direction":
        if stream:
            return _best((_not_itself(np.minimum(d + blur, across), i)
                          for d, across, i in _along(net, c, pts, phone, assets)), n)
        return _best((_not_itself(cone(o, COMPASS[c.way], HALF_CONE) + blur, i)
                      for o, i in _offsets(net, c.anchor, pts, phone, assets)), n)
    if c.kind == "marker":
        return np.array([FAR if a in c.ids else -FAR for a in net.ids])
    if c.kind == "type":
        return np.array([FAR if k == c.word else -FAR for k in net.kinds])
    return _ordinal(net, c, pts, phone)


def _ordinal(net: Network, c: Clause, pts: np.ndarray, phone) -> np.ndarray:
    """"Second culvert north of the bridge", counted along the roads that cross the bridge, or else along each road."""
    out = np.full(len(pts), -FAR)
    crossing = {r for r in net.roads for a in c.anchor.ids
                if net.on(r, net.xy).distance[net.index(a)] <= ON_ROAD}
    if c.way in ("upstream", "downstream"):
        runs = [(np.minimum(d, across), d, i) for d, across, i in _along(net, c, pts, phone, True)]
    else:
        runs = [(cone(o, COMPASS[c.way], HALF_CONE), np.hypot(*o.T), i)
                for o, i in _offsets(net, c.anchor, pts, phone, True)]
    for inside, far, itself in runs:
        for road in crossing or {r for r in net.road_of if r}:
            row = [i for i in range(len(pts)) if net.road_of[i] == road and inside[i] > 0 and i != itself
                   and (c.word is None or net.kinds[i] == c.word)]
            row.sort(key=lambda i: far[i])
            if len(row) < c.n:
                continue
            hit = pts[row[c.n - 1]]
            for i in row:
                d = float(np.hypot(*(pts[i] - hit)))
                out[i] = max(out[i], FAR if i == row[c.n - 1] else -d)
    return out


def _answered(net: Network, answers: list[Answer]) -> np.ndarray:
    ok = np.ones(len(net.ids), bool)
    side = _sides(net)
    for a in answers:
        if a.value is None:
            continue
        have = {"road": net.road_of, "bank": side, "type": net.kinds}.get(a.key, net.ids)
        ok &= np.array([h == a.value for h in have])
    return ok


def _sides(net: Network) -> list[str | None]:
    if not net.river:
        return [None] * len(net.ids)
    left = net.on(net.river, net.xy).left
    return ["left" if v > 5 else "right" if v < -5 else None for v in left]


def _question(net: Network, group: list[int], answers: list[Answer]) -> dict | None:
    """The question that leaves the fewest assets open whatever the answer is."""
    asked = {a.key for a in answers}
    found = []
    for key, have in (("road", net.road_of), ("bank", _sides(net)), ("type", net.kinds)):
        values = [have[i] for i in group]
        if key in asked or None in values or len(set(values)) < 2:
            continue
        found.append((max(values.count(v) for v in values), key, list(dict.fromkeys(values))))
    if found and len(group) > 1:
        _, key, values = min(found, key=lambda f: f[0])
        text = {"road": "Which road is it on?", "type": "What is it?",
                "bank": f"Which bank of {net.river}, looking downstream?"}[key]
        label = (lambda v: f"{v.capitalize()} bank") if key == "bank" else (lambda v: v[0].upper() + v[1:])
        have = {"road": net.road_of, "bank": _sides(net), "type": net.kinds}[key]
        return {"key": key, "text": text, "options": [
            {"value": v, "label": label(v), "assets": [net.ids[i] for i in group if have[i] == v]} for v in values]}
    if "which" in asked or "confirm" in asked:
        return None
    if len(group) == 1:
        return {"key": "confirm", "text": f"Is it {net.names[group[0]]}?", "options": [
            {"value": net.ids[group[0]], "label": f"Yes, {net.ids[group[0]]}", "assets": [net.ids[group[0]]]}]}
    middle = net.xy[group].mean(0)
    options = []
    for i in group[:6]:
        place = f"the one to the {word_for(net.xy[i] - middle)}" if len(group) <= 3 else net.road_of[i] or net.kinds[i]
        options.append({"value": net.ids[i], "label": f"{net.ids[i]}, {place}", "assets": [net.ids[i]]})
    return {"key": "which", "text": "What number is on the marker?", "options": options}


def nearest_pin(net: Network, fix: Fix | None, word: str | None) -> tuple[int, float] | None:
    """What a map does that only uses the phone: the closest asset, of the type named if one was."""
    if fix is None:
        return None
    d = np.hypot(*(net.xy - net.plane.to_xy([fix.lon, fix.lat])[0]).T)
    if word in net.kinds:
        d = np.where(np.array(net.kinds) == word, d, np.inf)
    i = int(d.argmin())
    return i, float(d[i])


def _crew_question(net: Network, aside: list[Clause], i: int, phone) -> str:
    c = aside[0]
    name = f"{net.names[i]}{' on ' + net.road_of[i] if net.road_of[i] else ''}"
    if len(aside) == 2:
        parts = " and ".join("your phone's position" if a.kind == "phone" else f"“{a.quote}”" for a in aside)
        return f"The rest of your note fits {name}, but {parts} do not. Is that the one?"
    if c.kind == "phone":
        d = float(np.hypot(*(net.xy[i] - phone)))
        across = ""
        if net.river:
            mine, theirs = OnLine(np.array([phone, net.xy[i]]), net.lines[net.river]).left
            across = ", across the river" if mine * theirs < 0 else ""
        return f"Your words fit {name}, but your phone was {d:,.0f} m away{across}. Did you report it from a distance?"
    return f"You said “{c.quote}”. Everything else fits {name}. Is that part a slip?"


def check(net: Network, reading: Reading) -> Reading:
    """Drops clauses that name things this map does not have. The page sends readings back, so they are not trusted."""
    known = set(net.ids)
    for c in reading.clauses:
        bad = (c.kind in ("road", "bank") and c.line not in net.lines) or (c.kind == "bank" and not c.side) \
            or (c.kind in ("near", "distance", "direction", "ordinal") and not c.anchor) \
            or (c.kind in ("direction", "ordinal") and not c.way) or (c.kind in ("near", "distance") and c.metres is None) \
            or (c.kind == "ordinal" and not c.n) or c.kind == "phone" \
            or (c.anchor and (not known.issuperset(c.anchor.ids) or (c.anchor.line and c.anchor.line not in net.lines)))
        if bad:
            raise ValueError(f"The part “{c.quote}” does not belong to this map.")
    return reading


def _phone_clause(fix: Fix, s: Settings) -> Clause:
    minutes = f"{fix.age / 60:.0f} min" if fix.age >= 90 else f"{fix.age:.0f} s"
    return Clause(kind="phone", source="phone", metres=phone_radius(fix, s),
                  quote=f"±{fix.accuracy:.0f} m, {minutes} before the note")


def decide(net: Network, reading: Reading, fix: Fix | None, s: Settings, answers: list[Answer] = (),
           dropped: list[int] = ()) -> dict:
    """`dropped` holds the numbers of clauses a person set aside. The phone's clause, when there is one, is number 0."""
    phone = net.plane.to_xy([fix.lon, fix.lat])[0] if fix else None
    clauses = ([_phone_clause(fix, s)] if fix else []) + list(reading.clauses)
    useless = {0} if fix and phone_radius(fix, s) > PHONE_USELESS else set()
    # "200 yards west of here" says the phone is not at the asset, so its circle would be wrong.
    if fix and any(c.kind == "distance" and c.anchor.phone for c in reading.clauses):
        useless |= {0}
        away = True
    else:
        away = False
    # A distance or direction from "here" says nothing once the phone's position is set aside.
    if fix is None or (0 in useless and not away) or 0 in dropped:
        useless |= {k for k, c in enumerate(clauses) if c.anchor and c.anchor.phone}
    used = [k for k in range(len(clauses)) if k not in useless and k not in dropped]
    table = {k: slack(net, c, s, net.xy, phone, fix) for k, c in enumerate(clauses) if k not in useless}

    said = _answered(net, answers)

    def worst(keys) -> np.ndarray:
        base = np.min([table[k] for k in keys], axis=0) if keys else np.full(len(net.ids), -FAR)
        return np.where(said, base, -FAR)

    total = worst(used)
    fits = [int(i) for i in np.flatnonzero(total >= 0)]
    could = [int(i) for i in sorted(np.flatnonzero(total > -s.gap) if s.gap else fits, key=lambda i: -total[i])]
    locating = [k for k in used if clauses[k].kind != "type"]
    word = next((c.word for c in reading.clauses if c.kind == "type"), None)
    settled = [a for a in answers if a.value is not None]

    state, asset, question, relax, reason = "none", None, None, [], ""
    if not locating:
        reason = "Nothing in the note or the phone's position says where this is."
    elif not could:
        for aside in chain(combinations(used, 1), combinations(used, 2)):
            if len(aside) == 2 and relax:
                break
            left = [j for j in used if j not in aside]
            if any(clauses[j].kind != "type" for j in left):
                rest = worst(left)
                hits = [int(i) for i in np.flatnonzero((rest >= 0) | (rest > -s.gap))]
                if hits:
                    hits.sort(key=lambda i: -min(table[k][i] for k in aside))
                    relax.append({"clauses": list(aside), "assets": [net.ids[i] for i in hits],
                                  "ask": _crew_question(net, [clauses[k] for k in aside], hits[0], phone)})
        relax.sort(key=lambda r: (len(r["assets"]), r["clauses"]))
        state = "conflict" if relax else "none"
        by_words = next((r["assets"] for r in relax if fix and r["clauses"] == [0]), [])
        if s.words_first and len(by_words) == 1 and len(locating) > 3:
            return decide(net, reading, fix, s, answers, [*dropped, 0]) | {
                "reason": f"The phone was somewhere else. {len(locating) - 1} facts in the words agree, and overrule it."}
        reason = ("The facts cannot all be true. " + ("Set one aside and the rest fit." if len(relax[0]["clauses"]) == 1
                                                      else "Two have to be set aside before the rest fit.") if relax else
                  "No asset on this map fits, even with two facts set aside. It may be missing from the map.")
    elif len(could) == 1 and (settled or (fits and len(locating) > 1)):
        state, asset = "placed", could[0]
        reason = "The crew's answer settles it." if settled else \
            f"{len(locating)} facts agree on one asset, and the next one is out by more than {s.gap:.0f} m."
    else:
        question = _question(net, could, list(answers))
        state = "ask" if question else "none"
        if len(could) > 1:
            closer = f" {len(could) - len(fits)} of them only just miss." if len(could) > len(fits) and fits else ""
            reason = f"{len(could)} assets could be meant.{closer} One answer narrows it."
        elif fits:
            reason = "Only one fact says where this is. A second one has to agree before a pin is set."
        else:
            reason = "One asset comes close, but no asset fits every fact."
        if not question:
            reason = "The crew cannot say more. Someone has to look on site."

    near = nearest_pin(net, fix, word)
    shown = sorted(range(len(net.ids)), key=lambda i: -total[i])[:8]
    return {
        "state": state, "asset": net.ids[asset] if asset is not None else None, "reason": reason,
        "question": question, "relax": relax, "could": [net.ids[i] for i in could],
        "clauses": [{**c.model_dump(exclude=None if c.kind == "marker" else {"ids"}), "number": k,
                     "allowed": round(allowed(c, s, _blur(c, s, fix))) if c.kind == "distance" else None, "useless": k in useless, "dropped": k in dropped,
                     "fits": [] if k in useless else [net.ids[i] for i in np.flatnonzero(table[k] >= 0)],
                     "slack": None if asset is None or k in useless else _metres(table[k][asset])}
                    for k, c in enumerate(clauses)],
        "rivals": [{"id": net.ids[i], "worst": _metres(total[i]),
                    "misses": [k for k in used if table[k][i] < 0]} for i in shown if total[i] > -FAR],
        "nearest": {"id": net.ids[near[0]], "metres": round(near[1])} if near else None,
    }


def _metres(v: float) -> int | None:
    return round(float(v)) if abs(v) < FAR else None


def areas(net: Network, reading: Reading, fix: Fix | None, s: Settings, across: int | None = None) -> dict:
    """Each clause as a bitmap over the map, one bit a cell, first row in the north."""
    if across is None:
        across = 320 if sum(map(len, net.lines.values())) < 500 else 100
    low, high = net.low - 250, net.high + 250
    cell = float((high - low).max() / across)
    cols, rows = (max(1, math.ceil(v / cell)) for v in high - low)
    x = low[0] + (np.arange(cols) + 0.5) * cell
    y = low[1] + rows * cell - (np.arange(rows) + 0.5) * cell
    pts = np.column_stack((np.tile(x, rows), np.repeat(y, cols)))
    phone = net.plane.to_xy([fix.lon, fix.lat])[0] if fix else None
    clauses = ([_phone_clause(fix, s)] if fix else []) + list(reading.clauses)
    corners = net.plane.to_lonlat([low, low + np.array([cols, rows]) * cell])
    masks = []
    for c in clauses:
        if c.kind not in ANY_AREA or (c.anchor and c.anchor.phone and phone is None):
            masks.append(None)
            continue
        inside = slack(net, c, s, pts, phone, fix, assets=False) >= 0
        masks.append(base64.b64encode(np.packbits(inside)).decode())
    return {"cols": cols, "rows": rows, "west": corners[0][0], "south": corners[0][1], "east": corners[1][0],
            "north": corners[1][1], "masks": masks}
