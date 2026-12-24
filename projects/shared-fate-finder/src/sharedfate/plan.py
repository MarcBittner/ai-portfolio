"""Group the areas into slices so that the fewest requests are lost, inside fixed totals.

Score = requests lost in other areas if every area breaks once for a minute
      + requests that wait too long during one minute of peak.

The second part uses Erlang C, the chance that an arriving request finds all servers busy:
    C(c, a) = (a^c / c!) (c / (c - a)) / (sum of a^k / k! for k < c  +  (a^c / c!) (c / (c - a)))
    late    = C(c, a) * exp(-(c / hold - rate) * patience),  with a = rate * hold
once with the processes of the slice as servers and once with its database connections.
"""

import math
from collections.abc import Iterator
from dataclasses import dataclass

EXACT_UP_TO = 9
PATIENCE = 1.0
FORMULA = "late = C(c, a) · e^(−(c / hold − rate) · 1 s), a = rate · hold, C = Erlang C"


@dataclass
class Inputs:
    areas: list[str]
    traffic: dict[str, float]  # requests per minute
    harm: dict[str, dict[str, float]]  # share of b lost when a breaks beside it
    stays: dict[str, dict[str, float]]  # the part of it that no cut removes
    uses_db: dict[str, float]
    processes: int = 4
    pool: int = 5
    db_limit: int = 100
    db_reserved: int = 10
    peak: float = 3.0
    busy_ms: float = 5.0
    query_ms: float = 10.0

    @classmethod
    def from_fate(cls, fate: dict, **settings) -> "Inputs":
        return cls(fate["areas"], fate["traffic"],
                   {a: {b: cell["lost"] for b, cell in row.items()} for a, row in fate["grid"].items()},
                   {a: {b: cell["stays"] for b, cell in row.items()} for a, row in fate["grid"].items()},
                   fate["uses_db"], **settings)

    @property
    def largest_slice(self) -> int:
        """A release runs the old and the new copy of one slice side by side: that must fit as well."""
        return (self.db_limit - self.db_reserved) // self.pool - self.processes


def erlang_c(servers: int, load: float) -> float:
    if load >= servers:
        return 1.0
    blocked = 1.0
    for n in range(1, servers + 1):
        blocked = load * blocked / (n + load * blocked)
    return blocked / (1 - load / servers * (1 - blocked))


def _late(servers: int, hold: float, rate: float) -> float:
    if rate * hold >= servers:
        return 1.0
    return erlang_c(servers, rate * hold) * math.exp(-(servers / hold - rate) * PATIENCE)


def fault_loss(group: tuple[str, ...], i: Inputs) -> float:
    beside = sum(i.traffic[b] * i.harm[a][b] for a in group for b in group if a != b)
    apart = sum(i.traffic[b] * i.stays[a][b] for a in group for b in i.areas if b not in group)
    return beside + apart


def peak_loss(group: tuple[str, ...], processes: int, i: Inputs) -> float:
    rate = sum(i.traffic[b] for b in group) * i.peak / 60
    queries = sum(i.traffic[b] * i.uses_db[b] for b in group) * i.peak / 60
    return 60 * (rate * _late(processes, i.busy_ms / 1000, rate)
                 + queries * _late(processes * i.pool, i.query_ms / 1000, queries))


def groupings(areas: list[str]) -> Iterator[list[tuple[str, ...]]]:
    if not areas:
        yield []
        return
    for rest in groupings(areas[1:]):
        yield [(areas[0],), *rest]
        for n, group in enumerate(rest):
            yield [*rest[:n], (areas[0], *group), *rest[n + 1:]]


class Search:
    def __init__(self, i: Inputs):
        self.i = i
        self.cap = min(i.largest_slice, i.processes)
        self.peaks: dict[tuple, list[float]] = {}
        self.faults: dict[tuple, float] = {}

    def _peaks(self, group: tuple) -> list[float]:
        if group not in self.peaks:
            self.peaks[group] = [peak_loss(group, n, self.i) for n in range(1, self.cap + 1)]
            self.faults[group] = fault_loss(group, self.i)
        return self.peaks[group]

    def price(self, slices: list[tuple]) -> tuple | None:
        """(score, fault loss, peak loss, processes per slice), with the processes shared out in the best way."""
        total = self.i.processes
        if not len(slices) <= total <= len(slices) * self.cap:
            return None
        best: list = [0.0] + [None] * total
        choices = []
        for index, group in enumerate(slices):
            peaks = self._peaks(group)
            left = len(slices) - index - 1
            step, chosen = [None] * (total + 1), [0] * (total + 1)
            for used, value in enumerate(best):
                if value is None:
                    continue
                for n in range(1, min(self.cap, total - used - left) + 1):
                    if step[used + n] is None or value + peaks[n - 1] < step[used + n] - 1e-12:
                        step[used + n], chosen[used + n] = value + peaks[n - 1], n
            best = step
            choices.append(chosen)
        if best[total] is None:
            return None
        counts, used = [], total
        for chosen in reversed(choices):
            counts.append(chosen[used])
            used -= chosen[used]
        faults = sum(self.faults[g] for g in slices)
        return faults + best[total], faults, best[total], counts[::-1]

    def even(self, slices: list[tuple], counts: list[int]) -> list[int]:
        """Move spare processes to the busiest slice, as long as it costs nothing."""
        counts = list(counts)
        load = [sum(self.i.traffic[a] for a in g) for g in slices]
        for _ in range(self.i.processes * len(slices)):
            order = sorted(range(len(slices)), key=lambda n: load[n] / counts[n])
            moved = False
            for source in order:
                for target in reversed(order):
                    if counts[source] < 2 or counts[target] >= self.cap or \
                            load[target] / counts[target] <= load[source] / (counts[source] - 1):
                        continue
                    here, there = self._peaks(slices[source]), self._peaks(slices[target])
                    change = (here[counts[source] - 2] - here[counts[source] - 1]
                              + there[counts[target]] - there[counts[target] - 1])
                    if change <= 1e-9:
                        counts[source] -= 1
                        counts[target] += 1
                        moved = True
                        break
                if moved:
                    break
            if not moved:
                break
        return counts


def _greedy(search: Search) -> list[list[tuple]]:
    """Start with every area alone and join the pair that costs least, until it fits and nothing improves."""
    slices = [(a,) for a in search.i.areas]
    seen = [slices]
    while len(slices) > 1:
        tried = []
        for a in range(len(slices)):
            for b in range(a + 1, len(slices)):
                joined = [g for n, g in enumerate(slices) if n not in (a, b)] + [slices[a] + slices[b]]
                tried.append((sum(fault_loss(g, search.i) for g in joined), len(tried), joined))
        slices = min(tried)[2]
        seen.append(slices)
    return seen


def _reason(plans: list[dict], today: dict | None, i: Inputs) -> str:
    first = plans[0]
    harmful = sorted(i.areas, key=lambda a: -sum(i.traffic[b] * i.harm[a][b] for b in i.areas if b != a))
    alone = [s["areas"][0] for s in first["slices"] if len(s["areas"]) == 1]
    alone = [a for a in harmful if a in alone]
    text = ""
    if today and len(first["slices"]) > 1:
        text = f"One service loses {today['score']:,.0f} requests by this count, this plan {first['score']:,.0f}. "
    if alone:
        text += f"It keeps {', '.join(alone)} apart, "
        text += f"and {harmful[0]} is the area that hurts the others most. " if harmful[0] in alone else "each alone. "
    if len(plans) > 1:
        gap = plans[1]["score"] - first["score"]
        text += f"The second plan loses {gap:,.0f} more." if gap >= 0.5 else (
            "The second plan loses as many; the first has fewer slices to look after or a more even load.")
    return text


def search(i: Inputs) -> dict:
    exact = len(i.areas) <= EXACT_UP_TO
    steady, limit = i.processes * i.pool, i.db_limit - i.db_reserved
    result = {"groupings": 0, "refused": 0, "exact": exact, "plans": [], "today": None, "formula": FORMULA,
              "connections": {"steady": steady, "limit": i.db_limit, "reserved": i.db_reserved,
                              "largest_slice": max(i.largest_slice, 0)}}
    if not i.areas:
        return {**result, "reason": "No routes, so nothing to group."}
    finder = Search(i)
    priced = []
    for slices in groupings(i.areas) if exact else _greedy(finder):
        result["groupings"] += 1
        price = finder.price(slices)
        if price is None:
            result["refused"] += 1
            continue
        load = max(sum(i.traffic[a] for a in g) / n for g, n in zip(slices, price[3], strict=True))
        priced.append((round(price[0], 6), len(slices), load, result["groupings"], slices, price))
    priced.sort(key=lambda p: p[:4])

    def describe(slices, price) -> dict:
        counts = finder.even(slices, price[3])
        rows = [{"areas": list(g), "processes": n, "connections": n * i.pool,
                 "requests_per_minute": round(sum(i.traffic[a] for a in g))}
                for g, n in zip(slices, counts, strict=True)]
        rows.sort(key=lambda r: -len(r["areas"]))
        return {"slices": rows, "score": price[0], "fault_loss": price[1], "peak_loss": price[2]}

    result["plans"] = [describe(p[4], p[5]) for p in priced[:3]]
    whole = [tuple(i.areas)]
    if (price := finder.price(whole)) is not None:
        result["today"] = describe(whole, price)
    if not result["plans"]:
        result["reason"] = (f"No plan fits. {i.processes} processes with {i.pool} connections each use {steady} "
                            f"connections, a release needs room for one more slice, there must be a process for "
                            f"every slice, and the database allows {limit} after its reserve.")
        return result
    how = f"All {result['groupings']} ways to group {len(i.areas)} areas were tried. " if exact else (
        f"With {len(i.areas)} areas there are too many ways to try, so this is a greedy search: "
        "good, but not proven best. ")
    result["reason"] = how + _reason(result["plans"], result["today"], i)
    return result
