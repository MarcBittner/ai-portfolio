"""Give each work order its pole: by number, then by position. A doubtful pair is listed, never merged."""
import re
from dataclasses import dataclass
from math import cos, radians

import duckdb

METRES_PER_DEGREE = 111_320


@dataclass(frozen=True)
class Settings:
    position_m: float = 15
    margin_m: float = 10
    id_check_m: float = 30


@dataclass
class Match:
    order_id: str
    pole_id: str | None
    how: str
    reason: str
    candidates: list[str]
    metres: float | None = None


def key(ref: str) -> str:
    parts = re.findall(r"[A-Z]+|\d+", re.sub(r"(?<=\d)\s+(?=\d)", "", (ref or "").upper()))
    if len(parts) > 1 and parts[0] in {"P", "POLE", "NO", "ID"}:
        parts = parts[1:]
    return "-".join(str(int(x)) if x.isdigit() else x for x in parts)


def _without_suffix(k: str) -> str | None:
    found = re.fullmatch(r"(.*\d)-[A-Z]", k)
    return found[1] if found else None


def metres(a: dict, b: dict) -> float | None:
    if a["lat"] is None or b["lat"] is None or a["lon"] is None or b["lon"] is None:
        return None
    north = (a["lat"] - b["lat"]) * METRES_PER_DEGREE
    east = (a["lon"] - b["lon"]) * METRES_PER_DEGREE * cos(radians(b["lat"]))
    return (north * north + east * east) ** 0.5


def _circuits_agree(order: dict, pole: dict) -> bool:
    return not order["circuit"] or not pole["circuit"] or key(order["circuit"]) == key(pole["circuit"])


def _near(poles: list[dict], orders: list[dict], within: float) -> dict[str, list[tuple[float, str]]]:
    """Poles within a distance of each order, nearest first."""
    placed = [o for o in orders if o["lat"] is not None and o["lon"] is not None]
    if not placed or not poles:
        return {}
    db = duckdb.connect(config={"threads": 1})
    columns = [[p["pole_id"] for p in poles], [p["lat"] for p in poles], [p["lon"] for p in poles],
               [o["order_id"] for o in placed], [o["lat"] for o in placed], [o["lon"] for o in placed]]
    rows = db.execute(
        """WITH p AS (SELECT unnest($1::VARCHAR[]) id, unnest($2::DOUBLE[]) lat, unnest($3::DOUBLE[]) lon),
                o AS (SELECT unnest($4::VARCHAR[]) id, unnest($5::DOUBLE[]) lat, unnest($6::DOUBLE[]) lon),
                d AS (SELECT o.id AS oid, p.id AS pid,
                        sqrt(pow((o.lat - p.lat) * $7, 2) + pow((o.lon - p.lon) * $7 * cos(radians(p.lat)), 2)) AS m
                      FROM o JOIN p ON p.lat BETWEEN o.lat - $8 / $7 AND o.lat + $8 / $7)
           SELECT oid, m, pid FROM d WHERE m <= $8 ORDER BY oid, m, pid""",
        [*columns, METRES_PER_DEGREE, within]).fetchall()
    db.close()
    out: dict[str, list[tuple[float, str]]] = {}
    for order_id, m, pole_id in rows:
        out.setdefault(order_id, []).append((m, pole_id))
    return out


def match(poles: list[dict], orders: list[dict], settings: Settings, hand: dict[str, str]) -> list[Match]:
    by_id = {p["pole_id"]: p for p in poles}
    by_key = {key(p["pole_id"]): p for p in poles}
    near = _near(poles, orders, max(settings.position_m, settings.id_check_m))
    done: dict[str, Match] = {}
    taken = set()
    held = set()

    def doubtful(order: dict, reason: str, candidates: list[str]) -> None:
        done[order["order_id"]] = Match(order["order_id"], None, "ambiguous", reason, candidates)
        held.update(candidates)

    for order in orders:
        pole_id = hand.get(order["order_id"])
        if pole_id in by_id and pole_id not in taken:
            done[order["order_id"]] = Match(order["order_id"], pole_id, "hand", "matched by hand", [pole_id],
                                            metres(order, by_id[pole_id]))
            taken.add(pole_id)

    claims: dict[str, list[dict]] = {}
    left = []
    for order in orders:
        if order["order_id"] in done:
            continue
        ref, k = order["pole_ref"], key(order["pole_ref"])
        exact = by_key.get(k) if k else None
        pole = exact or by_key.get(_without_suffix(k) or "")
        if not pole:
            left.append(order)
            continue
        away = metres(order, pole)
        others = [pid for m, pid in near.get(order["order_id"], []) if m <= settings.position_m]
        if away is not None and away > settings.id_check_m:
            where = f"the position is at pole {others[0]}" if others else "no pole stands at the position"
            doubtful(order, f"The number says pole {pole['pole_id']}, but that is {away:,.0f} m away and {where}.",
                     [pole["pole_id"], *others])
        elif away is None and not exact:
            doubtful(order, f"{ref.strip()} may be a different pole from {pole['pole_id']}, and there is no position "
                            "to check.", [pole["pole_id"]])
        elif away is None and not _circuits_agree(order, pole):
            doubtful(order, f"The number says pole {pole['pole_id']}, but the circuit is different "
                            f"({order['circuit']}, not {pole['circuit']}).", [pole["pole_id"]])
        else:
            claims.setdefault(pole["pole_id"], []).append(order)

    for pole_id, rivals in claims.items():
        if pole_id in taken:
            for order in rivals:
                doubtful(order, f"Pole {pole_id} already has an order, matched by hand.", [pole_id])
        elif len(rivals) > 1:
            for order in rivals:
                other = next(r for r in rivals if r is not order)
                doubtful(order, f"Order {other['order_id']} names pole {pole_id} too.", [pole_id])
        else:
            away = metres(rivals[0], by_id[pole_id])
            done[rivals[0]["order_id"]] = Match(
                rivals[0]["order_id"], pole_id, "id",
                "number agrees" + ("" if away is None else f", {away:.0f} m from the pole"), [pole_id], away)
            taken.add(pole_id)

    pairs = []
    for order in left:
        name = order["pole_ref"].strip()
        if order["lat"] is None or order["lon"] is None:
            reason = (f"No pole is numbered {name}, and there is no position." if name
                      else "The order has no pole number and no position.")
            done[order["order_id"]] = Match(order["order_id"], None, "none", reason, [])
            continue
        close = [(m, pid) for m, pid in near.get(order["order_id"], []) if m <= settings.position_m]
        same = [(m, pid) for m, pid in close if _circuits_agree(order, by_id[pid])]
        if not close:
            done[order["order_id"]] = Match(order["order_id"], None, "none",
                                            f"No pole within {settings.position_m:g} m of the position.", [])
        elif not same:
            done[order["order_id"]] = Match(
                order["order_id"], None, "none",
                f"Pole {close[0][1]} is at this position but on another circuit.", [pid for _, pid in close])
        elif len(same) > 1 and same[1][0] - same[0][0] < settings.margin_m:
            doubtful(order, f"Poles {same[0][1]} and {same[1][1]} are both close: {same[0][0]:.0f} m and "
                            f"{same[1][0]:.0f} m.", [pid for _, pid in same])
        elif same[0][1] in taken:
            done[order["order_id"]] = Match(order["order_id"], None, "none",
                                            f"Pole {same[0][1]} at this position already has an order.", [same[0][1]])
        else:
            pairs.append((same[0][0], same[0][1], order))

    # Best pairs first, over the whole file, so the result does not depend on the order of the rows.
    pairs.sort(key=lambda x: (x[0], x[1], x[2]["order_id"]))
    by_pole: dict[str, list[tuple[float, dict]]] = {}
    for m, pole_id, order in pairs:
        by_pole.setdefault(pole_id, []).append((m, order))
    for pole_id, rivals in by_pole.items():
        if pole_id in held:
            for _, order in rivals:
                doubtful(order, f"Pole {pole_id} is at this position, but another doubtful order points to it too.",
                         [pole_id])
            continue
        if len(rivals) > 1 and rivals[1][0] - rivals[0][0] < settings.margin_m:
            for _, order in rivals:
                doubtful(order, f"{len(rivals)} orders lie about equally close to pole {pole_id}.", [pole_id])
            continue
        m, first = rivals[0]
        done[first["order_id"]] = Match(first["order_id"], pole_id, "position", f"{m:.0f} m from the pole", [pole_id], m)
        taken.add(pole_id)
        for _, order in rivals[1:]:
            done[order["order_id"]] = Match(order["order_id"], None, "none",
                                            f"Order {first['order_id']} is closer to pole {pole_id}.", [pole_id])
    return [done[o["order_id"]] for o in orders]
