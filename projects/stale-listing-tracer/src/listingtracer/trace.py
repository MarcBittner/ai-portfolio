"""Reads a pipeline log and says, for every home, what each screen shows, whether it is wrong, and which step broke."""
import heapq
from collections import defaultdict
from dataclasses import dataclass, field

from .log import Line, clock
from .pipeline import DEFAULT_TTL_S

STATUS_WORDS = {"for_sale": "For sale", "pending": "Pending", "sold": "Sold", "off_market": "Off market", None: "unknown"}
SCREENS = (("search", "Search results", "index"), ("page", "Home page", "page"),
           ("dashboard", "Agent dashboard", "store"))
NAMES_A_VERSION = ("feed.published", "feed.received", "store.checkpoint", "store.write")
STEPS = {
    "refetch": "Fetch the newest version from the feed and write it to the listing store",
    "reindex": "Copy the home from the listing store to the search index",
    "evict": "Clear the saved copy of the home page",
}
CAUSES = {
    "late_overwrite": "An older update landed last",
    "failed_write": "A write failed and nobody tried again",
    "no_attempt": "The update never reached this step",
    "stale_fill": "An old page was saved just after the clear",
    "failed_evict": "Clearing the saved page failed",
    "never_evicted": "Nobody cleared the saved page",
    "never_received": "The feed's update never arrived",
    "unexplained": "The log does not show why",
}


@dataclass(slots=True)
class History:
    """What one home looked like over time, as (time, version) steps."""
    truth: list = field(default_factory=list)
    store: list = field(default_factory=list)
    index: list = field(default_factory=list)
    page: list = field(default_factory=list)
    copy: Line | None = None  # the fill or hit behind the page copy still alive at the end


def _step(steps: list, t: int, ver: int) -> None:
    if not steps or steps[-1][1] != ver:
        steps.append((t, ver))


def history(lines: list[Line], end: int) -> History:
    h = History()
    queue = [(x.t, n, x, None) for n, x in enumerate(lines)]
    held, until, copy_no, n = None, 0, 0, len(lines)
    while queue:
        t, _, x, expiry = heapq.heappop(queue)
        if x is None:
            if expiry == copy_no and h.copy:
                h.copy = None
                if held is not None:
                    _step(h.page, t, held)
            continue
        if x.kind in NAMES_A_VERSION and (not h.truth or x.ver > h.truth[-1][1]):
            h.truth.append((t, x.ver))
        if x.result != "ok":
            continue
        if x.kind in ("store.write", "store.checkpoint"):
            held = x.ver
            _step(h.store, t, held)
            if not h.copy:
                _step(h.page, t, held)
        if x.kind in ("index.write", "store.checkpoint"):
            _step(h.index, t, x.ver)
        elif x.kind == "page.evict":
            h.copy = None
            if held is not None:
                _step(h.page, t, held)
        elif x.kind == "page.fill" or (x.kind == "page.hit" and not h.copy):
            h.copy, copy_no, until = x, copy_no + 1, t + (x.ttl_s or DEFAULT_TTL_S) * 1000
            _step(h.page, t, x.ver)
            if until <= end:
                n += 1
                heapq.heappush(queue, (until, n, None, copy_no))
    return h


def spells(truth: list, shown: list, end: int) -> list[tuple[int, int]]:
    """The stretches of time in which a screen showed something older than the newest published version."""
    changes = sorted([(t, 0, v) for t, v in truth] + [(t, 1, v) for t, v in shown])
    out, now, since = [], [None, None], None
    for i, (t, which, ver) in enumerate(changes):
        now[which] = ver
        if i + 1 < len(changes) and changes[i + 1][0] == t:
            continue
        wrong = now[0] is not None and (now[1] is None or now[1] < now[0])
        if wrong and since is None:
            since = t
        elif not wrong and since is not None:
            out.append((since, t))
            since = None
    if since is not None:
        out.append((since, end))
    return out


def by_home(lines: list[Line]) -> dict[str, list[Line]]:
    homes = defaultdict(list)
    for x in lines:
        homes[x.home].append(x)
    return homes


def feed_conflict(lines: list[Line], ver: int) -> set[tuple]:
    """The different contents the feed sent under one version number, when there is more than one."""
    seen = {(x.status, x.price) for x in lines if x.ver == ver and x.kind in ("feed.published", "feed.received")}
    return seen if len(seen) > 1 else set()


def _money(price) -> str:
    return "unknown price" if price is None else f"${price:,.0f}"


def _words(value) -> str:
    return f"{STATUS_WORDS[value[0]]}, {_money(value[1])}"


def _span(seconds: float) -> str:
    seconds = round(seconds)
    if seconds < 120:
        return f"{seconds} s"
    return f"{seconds // 60} min" if seconds < 7200 else f"{seconds // 3600} h {seconds % 3600 // 60} min"


def _fault(hop: str, cause: str, evidence: list, text: str) -> dict:
    return {"hop": hop, "cause": cause, "title": CAUSES[cause], "text": text,
            "evidence": [x.no for x in evidence if x is not None]}


def _writer_fault(hop: str, lines: list[Line], truth: int, published: Line | None) -> dict:
    """Why the store or the index does not hold the newest version."""
    kind, name = (("store.write", "listing store") if hop == "store" else ("index.write", "search index"))
    writes = [x for x in lines if x.kind == kind]
    good = [x for x in writes if x.ver == truth and x.result == "ok"]
    if good:
        after = [x for x in writes if x.ver < truth and x.result == "ok" and x.t >= good[-1].t]
        if after:
            return _fault(hop, "late_overwrite", [good[-1], after[-1]],
                          f"The {name} had version {truth} at {clock(good[-1].t)}. At {clock(after[-1].t)} the older "
                          f"version {after[-1].ver} arrived late and was written over it. The write does not compare "
                          "versions.")
    failed = [x for x in writes if x.ver == truth and x.result == "error"]
    if failed:
        return _fault(hop, "failed_write", [failed[-1]],
                      f"The write of version {truth} to the {name} failed at {clock(failed[-1].t)} "
                      f"({failed[-1].error or 'error'}). The log shows no later attempt.")
    source = next((x for x in lines if x.kind == ("feed.received" if hop == "store" else "store.write")
                   and x.ver == truth and x.result == "ok"), published)
    return _fault(hop, "no_attempt", [source],
                  f"Version {truth} is known since {clock(source.t)}, but the log shows no write to the {name}.")


def _page_fault(lines: list[Line], truth: int, h: History) -> dict:
    copy = h.copy
    written = [x for x in lines if x.kind == "store.write" and x.ver == truth and x.result == "ok"]
    written = written[0] if written else None
    evicts = [x for x in lines if x.kind == "page.evict" and x.ver == truth]
    if copy.kind == "page.fill" and written:
        cleared = next((x for x in reversed(evicts) if x.result == "ok" and x.t <= copy.t), None)
        if cleared and copy.t - copy.ms <= written.t:
            return _fault("page", "stale_fill", [written, cleared, copy],
                          f"A visitor's request read version {copy.ver} just before version {truth} was stored at "
                          f"{clock(written.t)}. The page cache was cleared, and then that request saved its old copy. "
                          f"It stays for {_span(copy.ttl_s)}.")
        failed = next((x for x in evicts if x.result == "error" and x.t >= copy.t - copy.ms), None)
        if failed:
            return _fault("page", "failed_evict", [copy, failed],
                          f"The page was saved at {clock(copy.t)} with version {copy.ver}. Clearing it after version "
                          f"{truth} failed at {clock(failed.t)} ({failed.error or 'error'}) and was not tried again.")
        if not evicts:
            return _fault("page", "never_evicted", [copy, written],
                          f"Version {truth} was stored at {clock(written.t)}, but the log shows no clear of the page "
                          f"saved at {clock(copy.t)}.")
    return _fault("page", "unexplained", [copy],
                  f"The page serves version {copy.ver}, and the log does not show where that copy came from.")


def _harm(truth: tuple, wrong: dict[str, tuple]) -> str:
    """What the wrong screens tell people. `wrong` holds the status and price of each wrong screen."""
    word = STATUS_WORDS[truth[0]].lower()
    seen = [v for v in wrong.values() if v[0] is not None]
    if not seen:
        return "The log does not show what buyers see."
    if truth[0] in ("pending", "sold", "off_market"):
        if wrong.get("page", (None,))[0] == "for_sale":
            return f"Buyers can still ask to tour a home that is {word}."
        if wrong.get("search", (None,))[0] == "for_sale":
            return f"Search still shows a home that is {word} as for sale."
    who = "Buyers" if {"search", "page"} & wrong.keys() else "Agents"
    if truth[0] == "for_sale" and any(v[0] != "for_sale" for v in seen):
        return f"The home is for sale, and {who.lower()} are told it is {STATUS_WORDS[seen[0][0]].lower()}."
    if all(v[0] == truth[0] for v in seen) and any(v[1] != truth[1] for v in seen):
        return f"{who} see the wrong price. The right one is {_money(truth[1])}."
    return f"{who} see an out-of-date status."


def trace_home(home: str, lines: list[Line], end: int, target_s: int) -> dict:
    h = history(lines, end)
    by_ver, by_msg = {}, {}
    current = {"store": None, "index": None}
    for x in lines:
        if x.status is not None:
            by_ver[x.ver] = (x.status, x.price)
        if x.kind == "feed.received":
            by_msg[x.msg, x.ver] = (x.status, x.price)
        if x.result == "ok" and x.kind in ("store.write", "index.write", "store.checkpoint"):
            value = by_msg.get((x.msg, x.ver)) or by_ver.get(x.ver, (None, None))
            for hop in ("store", "index") if x.kind == "store.checkpoint" else (x.kind.split(".")[0],):
                current[hop] = value
    truth_at, truth = h.truth[-1] if h.truth else (lines[0].t, 0)
    published = next((x for x in lines if x.ver == truth and x.kind != "page.hit"), lines[0])
    contents = feed_conflict(lines, truth)
    held = {hop: steps[-1][1] if steps else None for hop, steps in
            (("store", h.store), ("index", h.index), ("page", h.page))}
    page_value = current["store"] if held["page"] == held["store"] else by_ver.get(held["page"], (None, None))
    values = {"store": current["store"], "index": current["index"], "page": page_value}

    surfaces, wrong_since = [], {}
    for sid, label, hop in SCREENS:
        past = spells(h.truth, getattr(h, hop), end)
        wrong = held[hop] is None and bool(h.truth) or held[hop] is not None and held[hop] < truth
        if wrong and past:
            wrong_since[hop] = past[-1][0]
        value = values[hop] or (None, None)
        surfaces.append({"id": sid, "label": label, "ver": held[hop], "status": value[0], "price": value[1],
                         "state": "wrong" if wrong else "right",
                         "since": clock(wrong_since[hop]) if hop in wrong_since else None,
                         "wrong_s": (end - wrong_since[hop]) // 1000 if hop in wrong_since else 0})

    received = any(x.ver == truth and x.kind in ("feed.received", "store.write", "store.checkpoint") for x in lines)
    faults, plan = [], []
    if "store" in wrong_since:
        if received:
            faults.append(_writer_fault("store", lines, truth, published))
        else:
            faults.append(_fault("feed", "never_received", [published],
                                 f"The feed published version {truth} at {clock(published.t)}. The log shows no message "
                                 "with it, so every screen agrees on the old answer."))
        plan.append("refetch")
    elif "index" in wrong_since:
        faults.append(_writer_fault("index", lines, truth, published))
    if "page" in wrong_since and "store" not in wrong_since and h.copy:
        faults.append(_page_fault(lines, truth, h))
    if held["index"] != truth and h.truth:
        plan.append("reindex")
    if h.copy and h.copy.ver != truth:
        plan.append("evict")

    age = (end - truth_at) / 1000
    longest_ms = max((end - t for t in wrong_since.values()), default=0)
    wrong_s = max((s["wrong_s"] for s in surfaces), default=0)
    if contents:
        verdict, faults, plan = "conflict", [], []
    elif not wrong_since:
        verdict = "right"
    elif longest_ms <= target_s * 1000 and all(f["cause"] in ("no_attempt", "never_received") for f in faults):
        verdict = "in_time"
    else:
        verdict = "wrong"
    truth_value = by_ver.get(truth, (None, None))
    bad = [values[hop] or (None, None) for hop in wrong_since]
    shown = {sid: values[hop] or (None, None) for sid, _, hop in SCREENS if hop in wrong_since}
    harm = _harm(truth_value, shown) if verdict == "wrong" else ""
    if contents:
        harm = (f"The feed sent version {truth} with two different contents: "
                + " and ".join(sorted(_words(c) for c in contents)) + ". Code cannot choose. Ask the feed which is right.")
    elif verdict == "in_time":
        harm = f"Version {truth} is {_span(age)} old and still inside the {_span(target_s)} target."
    return {
        "home": home, "address": next((x.address for x in lines if x.address), None), "verdict": verdict,
        "truth": {"ver": truth, "status": truth_value[0], "price": truth_value[1], "at": clock(truth_at)},
        "surfaces": surfaces, "faults": faults, "harm": harm, "wrong_s": wrong_s,
        "gone": truth_value[0] != "for_sale" and any(v[0] == "for_sale" for v in bad),
        "plan": [{"type": s, "text": STEPS[s]} for s in plan],
        "late_message": next((x.msg for x in reversed(lines) if x.kind == "feed.received" and x.ver < truth), None),
        "lines": [x.no for x in lines],
    }


def trace(lines: list[Line], target_s: int) -> dict:
    if not lines:
        return {"homes": [], "end": None}
    end = max(x.t for x in lines)
    homes = [trace_home(home, rows, end, target_s) for home, rows in by_home(lines).items()]
    rank = {"wrong": 0, "conflict": 1, "in_time": 2, "right": 3}
    homes.sort(key=lambda h: (rank[h["verdict"]], not h["gone"], -h["wrong_s"], h["home"]))
    return {"homes": homes, "end": clock(end)}


def late_homes(lines: list[Line], end: int, target_s: int) -> tuple[list[str], int]:
    """Homes that stayed wrong on some screen for longer than the target, and page views that showed an old version."""
    late, wrong_views = [], 0
    for home, rows in by_home(lines).items():
        h = history(rows, end)
        if any(b - a > target_s * 1000 for steps in (h.store, h.index, h.page) for a, b in spells(h.truth, steps, end)):
            late.append(home)
        truth = 0
        for x in rows:
            if x.kind in NAMES_A_VERSION:
                truth = max(truth, x.ver)
            elif x.kind in ("page.fill", "page.hit") and x.ver < truth:
                wrong_views += 1
    return sorted(late), wrong_views
