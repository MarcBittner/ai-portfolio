"""What a visitor does with the ledger: compare reports, take in messages, send a corrected report, replay."""
import json
import random
from collections import Counter

from . import sample
from .ledger import State, resolve
from .messages import clock, local, short_day
from .store import Full, Store

MAX_STEPS = 120


class Refused(ValueError):
    pass


def state(store: Store, w: str, upto: int | None = None, rule: str = "revision") -> State:
    return resolve(*store.winners(w, upto, rule))


def _facts(s: State) -> list[dict]:
    keep = ("line", "name", "station", "ordered", "spots", "rate", "cents")
    return [{k: r[k] for k in keep} for r in s.lines]


def _note_step(store: Store, w: str, what: dict) -> None:
    with store.transaction() as db:
        db.execute("INSERT INTO step SELECT ?1, (SELECT COUNT(*) FROM step WHERE workspace = ?1), ?2", (w, json.dumps(what)))


def _file_report(store: Store, w: str, sent: str) -> None:
    seq, now = store.last(w), state(store, w)
    with store.transaction() as db:
        db.execute("INSERT INTO report SELECT ?1, (SELECT COUNT(*) + 1 FROM report WHERE workspace = ?1), ?2, ?3, ?4, ?5, ?6",
                   (w, seq, sent, now.total, now.spots, json.dumps(_facts(now))))


def start(store: Store, started: str = "sample", steps: list[dict] | None = None) -> str:
    """A new workspace. With steps it repeats what a visitor did before the server slept."""
    w = store.open(started)
    if started == "sample":
        with store.transaction():
            for received, m in sample.BEFORE:
                store.deliver(w, m, received)
            _file_report(store, w, sample.SENT)
            for received, m in sample.AFTER:
                store.deliver(w, m, received)
    for s in steps or []:
        if "next" in s:
            deliver_next(store, w, s["next"])
        elif "paste" in s:
            paste(store, w, s["paste"])
        elif "send" in s:
            send(store, w, store.last(w))
    return w


def _taken(store: Store, w: str) -> int:
    return store.one("SELECT COUNT(*) AS n FROM step WHERE workspace = ? AND what LIKE '{\"next\"%'", w)["n"]


def deliver_next(store: Store, w: str, place: int) -> None:
    """`place` is the queue position the visitor saw, so a double click delivers one message, not two."""
    with store.transaction():
        if store.one("SELECT started FROM workspace WHERE id = ?", w)["started"] == "sample" and \
                place == _taken(store, w) < len(sample.QUEUE):
            store.deliver(w, sample.QUEUE[place]["message"], sample.QUEUE[place]["received"])
            _note_step(store, w, {"next": place})


def paste(store: Store, w: str, text: str) -> dict:
    lines = [(n, x.strip()) for n, x in enumerate(text.splitlines(), 1) if x.strip()]
    if not lines:
        raise Refused("Paste at least one message.")
    refused = []
    with store.transaction():
        for n, x in lines:
            if reason := store.deliver(w, x, "pasted"):
                refused.append({"row": n, "reason": reason})
        _note_step(store, w, {"paste": text})
    return {"filed": len(lines) - len(refused), "refused": refused}


def send(store: Store, w: str, seq: int) -> None:
    with store.transaction():
        if seq != store.last(w):
            raise Refused("New messages came in since you looked. Read the page again, then send.")
        now = state(store, w)
        if not now.lines:
            raise Refused("There is no buy line to report on yet.")
        if now.holds:
            raise Refused(f"On hold: {now.holds[0]['text']}")
        before = store.one("SELECT lines FROM report WHERE workspace = ? ORDER BY version DESC LIMIT 1", w)
        if before and json.loads(before["lines"]) == _facts(now):
            raise Refused("Nothing on the report has changed since the last version.")
        _file_report(store, w, "by you")
        _note_step(store, w, {"send": True})


def _title(m: dict, zones: dict[str, str]) -> str:
    body = json.loads(m["body"])
    if m["kind"] == "log":
        return f"{m['station']} log for {short_day(body['date'])}, revision {m['revision']}"
    if m["kind"] == "line":
        return f"Order {m['key']}, revision {m['revision']}"
    if m["kind"] == "station":
        return f"{m['station']} time zone, revision {m['revision']}"
    if m["station"] not in zones:
        return f"Detection {m['key']} on {m['station']}"
    day, second, _ = local(body["at"], zones[m["station"]])
    return f"Detection {m['key']}, {m['station']} {short_day(day)} {clock(second)}"


def _moves(a: State, b: State) -> list[dict]:
    old, new, out = {r["line"]: r for r in a.lines}, {r["line"]: r for r in b.lines}, []
    empty = {"spots": 0, "rate": 0, "cents": 0}
    for name in sorted(old.keys() | new.keys()):
        x, y = old.get(name, empty), new.get(name, empty)
        if (x["spots"], x["rate"]) != (y["spots"], y["rate"]):
            out.append({"line": name, "spots": [x["spots"], y["spots"]], "rate": [x["rate"], y["rate"]],
                        "cents": y["cents"] - x["cents"]})
    return out


def _bridge(store: Store, w: str, first: int, last: int) -> list[dict]:
    """The ledger before and after each delivery. Each step is the difference, so the steps add up to the whole."""
    rows = store.all("SELECT d.seq, d.received, m.id, m.kind, m.key, m.revision, m.station, m.body, "
                     "EXISTS (SELECT 1 FROM delivery e WHERE e.message = m.id AND e.seq < d.seq) AS again, "
                     "(SELECT MAX(o.revision) FROM message o JOIN delivery e ON e.message = o.id "
                     " WHERE o.workspace = d.workspace AND o.kind = m.kind AND o.key = m.key AND e.seq < d.seq) AS newest "
                     "FROM delivery d JOIN message m ON m.id = d.message "
                     "WHERE d.workspace = ? AND d.seq > ? AND d.seq <= ? ORDER BY d.seq", w, first, last)
    if len(rows) > MAX_STEPS:
        raise Full(f"More than {MAX_STEPS} messages since the last report. Reset the page and paste fewer.")
    zones = {m["station"]: m["body"]["tz"] for m in store.winners(w, last)[0] if m["kind"] == "station"}
    before, shortcut, out = state(store, w, first), state(store, w, first, "arrival").total, []
    for m in rows:
        after, other = state(store, w, m["seq"]), state(store, w, m["seq"], "arrival").total
        had, has = {h["text"] for h in before.holds}, {h["text"] for h in after.holds}
        clash = any(h["why"] == "conflict" and h["text"] not in had for h in after.holds)
        if m["again"]:
            result = "Delivered before. Ignored."
        elif clash:
            result = "Contradicts a file with the same number. Neither is used."
        elif m["newest"] and m["newest"] > m["revision"]:
            result = f"Older than revision {m['newest']}. Kept, not used."
        else:
            result = "Used."
        out.append({"seq": m["seq"], "received": m["received"], "title": _title(m, zones), "result": result,
                    "cents": after.total - before.total, "spots": after.spots - before.spots, "moves": _moves(before, after),
                    "held": sorted(has - had), "cleared": sorted(had - has),
                    "shortcut": other - shortcut})
        before, shortcut = after, other
    return out


def view(store: Store, w: str, base: int | None = None) -> dict:
    """Everything the page shows. `base` is the sent version to compare with; the last one by default."""
    with store.lock:
        seq, now = store.last(w), state(store, w)
        reports = store.all("SELECT version, seq, sent, cents, spots, lines FROM report WHERE workspace = ? ORDER BY version", w)
        chosen = next((r for r in reports if r["version"] == base), reports[-1] if reports else None)
        steps, sent_lines, same = [], {}, None
        if chosen:
            stored = json.loads(chosen["lines"])
            sent_lines = {r["line"]: r for r in stored}
            same = _facts(state(store, w, chosen["seq"])) == stored
            steps = _bridge(store, w, chosen["seq"], seq)
        taken = _taken(store, w)
        started = store.one("SELECT started FROM workspace WHERE id = ?", w)["started"]
        coming = sample.QUEUE[taken] if started == "sample" and taken < len(sample.QUEUE) else None
        counts = store.one("SELECT COUNT(*) AS deliveries, COUNT(DISTINCT message) AS messages FROM delivery WHERE workspace = ?", w)
        zones = {**sample.ZONES}
        return {
            "id": w, "seq": seq, "started": started, "campaign": sample.CAMPAIGN if started == "sample" else "Your messages",
            "now": {"cents": now.total, "spots": now.spots, "fingerprint": now.fingerprint},
            "shortcut": state(store, w, None, "arrival").total,
            "base": chosen and {k: chosen[k] for k in ("version", "seq", "sent", "cents", "spots")},
            "base_recomputed": same,
            "reports": [{k: r[k] for k in ("version", "sent", "cents", "spots")} for r in reports],
            "current": bool(reports) and json.loads(reports[-1]["lines"]) == _facts(now),
            "steps": steps, "holds": now.holds, "questions": now.questions,
            "lines": [{**r, "sent": sent_lines.get(r["line"])} for r in now.lines],
            "airings": [{**vars(a), "time": clock(a.second), "day": short_day(a.date)} for a in now.airings],
            "refused": store.all("SELECT text, reason, received FROM refused WHERE workspace = ? ORDER BY rowid", w),
            "queue": {"place": taken, "left": len(sample.QUEUE) - taken if started == "sample" else 0,
                      "next": coming and {"title": _title({**_as_row(coming["message"])}, zones),
                                          "hint": coming["hint"], "message": coming["message"]}},
            "counts": counts,
            "history": [json.loads(r["what"]) for r in store.all("SELECT what FROM step WHERE workspace = ? ORDER BY n", w)],
        }


def _as_row(raw: dict) -> dict:
    return {"kind": raw["kind"], "key": "", "revision": raw["revision"], "station": raw["station"], "body": json.dumps(raw)}


def replay(store: Store, w: str, orders: int) -> dict:
    """Files the same messages again in shuffled orders, one in ten of them twice, each time in an empty store."""
    raws = store.all("SELECT m.id, m.kind, m.key, m.revision, m.station, m.hash, m.body FROM delivery d "
                     "JOIN message m ON m.id = d.message WHERE d.workspace = ? ORDER BY d.seq", w)
    ours, theirs = Counter(), Counter()
    now = state(store, w)
    shelf = Store(":memory:")
    for n in range(orders):
        rng = random.Random(n)
        mixed = raws + rng.sample(raws, len(raws) // 10)
        rng.shuffle(mixed)
        copy = shelf.open()
        with shelf.transaction() as db:
            db.executemany("INSERT INTO message (workspace, kind, key, revision, station, hash, body) VALUES (?, ?, ?, ?, ?, ?, ?) "
                           "ON CONFLICT (workspace, hash) DO NOTHING",
                           [(copy, m["kind"], m["key"], m["revision"], m["station"], m["hash"], m["body"]) for m in mixed])
            db.executemany("INSERT INTO delivery SELECT ?1, ?2, id, '' FROM message WHERE workspace = ?1 AND hash = ?3",
                           [(copy, i, m["hash"]) for i, m in enumerate(mixed, 1)])
        s = state(shelf, copy)
        ours[s.fingerprint, s.total] += 1
        theirs[state(shelf, copy, None, "arrival").total] += 1
        with shelf.transaction() as db:
            db.execute("DELETE FROM workspace WHERE id = ?", (copy,))
    shelf.db.close()
    return {"orders": orders, "deliveries": len(raws) + len(raws) // 10,
            "ledger": [{"cents": c, "orders": k, "same": f == now.fingerprint} for (f, c), k in ours.most_common()],
            "shortcut": [{"cents": c, "orders": k} for c, k in sorted(theirs.items())]}


