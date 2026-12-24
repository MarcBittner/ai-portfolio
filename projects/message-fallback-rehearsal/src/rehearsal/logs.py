"""Reads a log in any column names: finds which column is what, then checks who got what.

A model may propose the columns. Code accepts the proposal only when every row can be read with it.
"""
import csv
import io
import json
import re
from collections import Counter, defaultdict
from datetime import UTC, datetime

MAX_ROWS, MAX_CHARS, MAX_COLUMNS = 20_000, 3_000_000, 60
MEANINGS = ("sent", "delivered", "read", "failed", "ignore")
RANK = {"sent": 0, "failed": 1, "delivered": 2, "read": 3}
NAMES = {
    "time": ["time", "timestamp", "at", "date", "event_time", "created_at", "occurred_at", "ts", "received_at"],
    "order": ["order", "order_id", "client_reference", "client_ref", "reference", "ref", "correlation_id", "customer_id", "external_id", "metadata"],
    "message": ["message_id", "messageid", "msg_id", "sid", "message", "msgid", "id"],
    "channel": ["channel", "via", "type", "product", "medium"],
    "status": ["status", "state", "kind", "event", "event_type", "code", "dlr"],
}
WORDS = {
    "read": ("read", "seen", "displayed", "opened"),
    "delivered": ("delivered", "delivrd", "dlvrd", "delivery_success", "received"),
    "failed": ("failed", "undelivered", "undeliv", "rejected", "rejectd", "expired", "error", "deleted", "blocked", "bounced"),
    "sent": ("sent", "accepted", "acceptd", "queued", "enroute", "submitted", "dispatched", "buffered", "processing"),
}


class LogError(ValueError):
    pass


def _flat(value, path="") -> dict[str, str]:
    if isinstance(value, dict):
        out = {}
        for k, v in value.items():
            out |= _flat(v, f"{path}.{k}" if path else str(k))
        return out
    return {path: "" if value is None else value if isinstance(value, str) else json.dumps(value)}


def rows(text: str) -> list[dict[str, str]]:
    if len(text) > MAX_CHARS:
        raise LogError("The log is longer than 3,000,000 characters. Paste one hour or one day of it.")
    text = text.strip().lstrip("\ufeff")
    if not text:
        raise LogError("The log is empty. Paste some lines first.")
    out = []
    if text[0] in "[{":
        try:
            whole = json.loads(text)
            items = whole if isinstance(whole, list) else [whole]
        except (ValueError, RecursionError):
            items = []
            for n, line in enumerate(text.splitlines(), 1):
                if line.strip():
                    try:
                        items.append(json.loads(line))
                    except (ValueError, RecursionError):
                        raise LogError(f"Line {n} is not valid JSON.") from None
        for n, item in enumerate(items, 1):
            if not isinstance(item, dict):
                raise LogError(f"Entry {n} is not an object with named fields.")
            try:
                out.append(_flat(item))
            except RecursionError:
                raise LogError(f"Entry {n} is nested too deeply.") from None
    else:
        reader = csv.reader(io.StringIO(text))
        try:
            table = [r for r in reader if any(c.strip() for c in r)]
        except csv.Error as e:
            raise LogError(f"Line {reader.line_num}: {e}.") from None
        head = [h.strip() for h in table[0]] if table else []
        if len(head) < 3 or len(set(head)) < len(head) or "" in head:
            raise LogError("The first line must name the columns, each once, separated by commas.")
        for n, r in enumerate(table[1:], 2):
            if len(r) != len(head):
                raise LogError(f"Line {n} has {len(r)} values, but there are {len(head)} columns.")
            out.append(dict(zip(head, (c.strip() for c in r), strict=True)))
    if len(out) < 2:
        raise LogError("At least two entries are needed.")
    if len(out) > MAX_ROWS:
        raise LogError("The log has more than 20,000 entries. Paste a shorter time.")
    if len(columns(out)) > MAX_COLUMNS:
        raise LogError("The log has more than 60 columns.")
    return out


def columns(data: list[dict[str, str]]) -> list[str]:
    return list(dict.fromkeys(c for r in data for c in r))


def when(value: str) -> float | None:
    """Seconds, from ISO time or from a Unix time in seconds or milliseconds."""
    try:
        n = float(value)
        if 1e9 <= n < 1e10:
            return n
        return n / 1000 if 1e12 <= n < 1e13 else None
    except ValueError:
        pass
    try:
        t = datetime.fromisoformat(value.strip())
    except ValueError:
        return None
    return (t if t.tzinfo else t.replace(tzinfo=UTC)).timestamp()


def meaning(word: str) -> str:
    w = word.lower().strip()
    if any(x in w for x in ("undeliver", "not_deliver", "not deliver")):
        return "failed"
    return next((m for m, names in WORDS.items() if any(n in w for n in names)), "")


def guess(data: list[dict[str, str]]) -> dict:
    """The columns by their names and values, without a model."""
    cols = columns(data)

    def pick(role: str, fits) -> str:
        best, top = "", 0
        for c in cols:
            values = [r.get(c, "") for r in data[:300]]
            tail = re.sub(r"(?<=[a-z])(?=[A-Z])", "_", c.split(".")[-1]).lower().replace("-", "_")
            score = next((3 - i / 20 for i, n in enumerate(NAMES[role]) if tail == n), 0) or (1 if any(n in tail for n in NAMES[role][:4]) else 0)
            if score > top and fits(values):
                best, top = c, score
        return best
    filled = [r for r in data]
    status = pick("status", lambda v: sum(bool(meaning(x)) for x in v) >= len(v) * 0.5)
    m = {
        "time": pick("time", lambda v: all(when(x) is not None for x in v)),
        "status": status,
        "message": pick("message", lambda v: all(v) and len(set(v)) > 1),
        "channel": pick("channel", lambda v: 1 <= len(set(v)) <= 8),
        "order": "",
    }
    m["order"] = pick("order", lambda v: all(v)) if m["message"] else ""
    if m["order"] == m["message"]:
        m["order"] = ""
    m["statuses"] = {s: meaning(s) for s in sorted({r.get(status, "") for r in filled})[:40]} if status else {}
    return m


def problems(data: list[dict[str, str]], m: dict) -> list[str]:
    """What stops this choice of columns from being used. Empty when every row can be read."""
    out, cols = [], columns(data)
    for role in ("time", "order", "message", "status"):
        if m.get(role) not in cols:
            out.append(f"Choose the column that holds the {'order or customer number' if role == 'order' else 'message id' if role == 'message' else role}.")
    if m.get("channel") and m["channel"] not in cols:
        out.append("The channel column is not in the log.")
    if out:
        return out
    if len({m[k] for k in ("time", "order", "message", "status")}) < 4:
        return ["One column cannot have two meanings."]
    for n, r in enumerate(data, 1):
        if when(r.get(m["time"], "")) is None:
            out.append(f"Entry {n}: \"{r.get(m['time'], '')[:40]}\" in {m['time']} is not a time.")
            break
    for role in ("order", "message"):
        n = next((n for n, r in enumerate(data, 1) if not r.get(m[role])), None)
        if n:
            out.append(f"Entry {n} has no value in {m[role]}.")
    known = m.get("statuses") or {}
    unknown = sorted({r.get(m["status"], "") for r in data if known.get(r.get(m["status"], "")) not in MEANINGS})
    if unknown:
        out.append(f"Say what {'these statuses mean' if len(unknown) > 1 else 'this status means'}: {', '.join(repr(u[:40]) for u in unknown[:8])}.")
    owners = defaultdict(set)
    for r in data:
        owners[r.get(m["message"], "")].add(r.get(m["order"], ""))
    shared = next((k for k, v in owners.items() if len(v) > 1), None)
    if shared:
        out.append(f"Message {shared[:40]} belongs to {len(owners[shared])} orders, so {m['order']} or {m['message']} is the wrong column.")
    return out


def audit(data: list[dict[str, str]], m: dict, deadline: int, waits: tuple[int, ...]) -> dict:
    """Who got two messages, none, or a late one, as far as the receipts in the log show it."""
    if when(data[0][m["time"]]) > when(data[-1][m["time"]]):
        data = data[::-1]  # an export with the newest line first
    orders = defaultdict(list)
    for n, r in enumerate(data):
        status = m["statuses"][r[m["status"]]]
        if status != "ignore":
            orders[r[m["order"]]].append({"n": n, "at": when(r[m["time"]]), "message": r[m["message"]], "status": status,
                                          "word": r[m["status"]], "channel": r.get(m["channel"], "") if m.get("channel") else ""})
    count, cases, first_delays = Counter(), [], []
    repeats = backwards = 0
    for ref, events in orders.items():
        latest: dict[str, str] = {}
        seen = set()
        for e in events:
            key = (e["message"], e["word"])
            repeats += key in seen
            if e["message"] in latest and RANK[e["status"]] < RANK[latest[e["message"]]]:
                backwards += 1
            seen.add(key)
            latest[e["message"]] = max(latest.get(e["message"], e["status"]), e["status"], key=RANK.get)
        events.sort(key=lambda e: (e["at"], e["n"]))
        start = events[0]["at"]
        got: dict[str, float] = {}
        for e in events:
            if e["status"] in ("delivered", "read"):
                got.setdefault(e["message"], e["at"] - start)
        times = sorted(got.values())
        first = events[0]["message"]
        if first in got:
            first_delays.append(got[first])
        outcome = "twice" if len(got) > 1 else "no receipt" if not got else "late" if times[0] > deadline else "ok"
        count[outcome] += 1
        if outcome != "ok":
            cases.append({"order": ref, "outcome": outcome, "gap": round(times[1] - times[0], 1) if len(times) > 1 else None,
                          "after": round(times[0], 1) if times else None,
                          "events": [{**{k: e[k] for k in ("message", "status", "word", "channel")}, "at": round(e["at"] - start, 1)} for e in events[:40]]})
    rank = {"twice": 0, "no receipt": 1, "late": 2}
    cases.sort(key=lambda c: rank[c["outcome"]])
    n = len(first_delays)
    return {"entries": len(data), "orders": len(orders), "count": {k: count[k] for k in ("ok", "twice", "no receipt", "late")}, "repeats": repeats, "backwards": backwards,
            "cases": cases[:60], "receipts": n,
            "waits": [{"wait": w, "after": sum(d > w for d in first_delays), "share": round(sum(d > w for d in first_delays) * 100 / n, 1)} for w in waits] if n else []}
