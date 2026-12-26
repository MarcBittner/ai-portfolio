"""One visitor's desk: the claims, the files that went out and came in, and the steps that change them."""

import json
import os
import re
import secrets
import sqlite3
import tempfile
import time
from contextlib import contextmanager
from datetime import datetime, timedelta
from functools import lru_cache
from pathlib import Path

from . import clearing, sample
from .decide import decide, merge
from .fix import NAMES
from .x12 import FileError, Read, build_837, read

PATH = Path(os.environ.get("DESK_DB", Path(tempfile.gettempdir()) / "claim-desk.sqlite"))
MAX_DESKS, MAX_FILES = 300, 60
EDITABLE = {"member_id": r"[A-Z0-9]{2,20}", "member_dob": r"\d{4}-\d\d-\d\d", "dx": r"[A-Z0-9]{3,7}", "cpt": r"[A-Z0-9]{5}", "relation": r"self|dependent"}


class Gone(LookupError):
    pass


class Refused(ValueError):
    pass


@contextmanager
def work(write: bool = True):
    """BEGIN IMMEDIATE takes the write lock before the first read, so two sends cannot both see a claim as unsent."""
    db = sqlite3.connect(PATH, timeout=20, isolation_level=None)
    db.row_factory = sqlite3.Row
    try:
        db.execute("PRAGMA foreign_keys = ON")
        db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
        yield db
        db.execute("COMMIT")
    except BaseException:
        if db.in_transaction:
            db.execute("ROLLBACK")
        raise
    finally:
        db.close()


def prepare() -> None:
    db = sqlite3.connect(PATH, timeout=20)
    db.execute("PRAGMA journal_mode = WAL")
    db.executescript(Path(__file__).with_name("store.sql").read_text())
    db.close()


@lru_cache(maxsize=512)
def parsed(body: str) -> Read:
    return read(body)


def _add(db: sqlite3.Connection, desk: str, kind: str, control: str, at: datetime, body: str, arrived: bool = False, visible: datetime | None = None) -> None:
    seq = db.execute("SELECT COALESCE(MAX(seq), 0) + 1 FROM file WHERE desk = ?", (desk,)).fetchone()[0]
    if seq > MAX_FILES:
        raise Refused("This desk holds as many files as it can. Press Reset sample data to start again.")
    db.execute("INSERT INTO file VALUES (?, ?, ?, ?, ?, ?, ?, ?)", (desk, seq, kind, control, at.isoformat(timespec="minutes"), body, int(arrived), visible.isoformat(timespec="minutes") if visible else ""))


def _open(db: sqlite3.Connection, desk: str) -> dict:
    row = db.execute("SELECT * FROM desk WHERE id = ?", (desk,)).fetchone()
    if not row:
        raise Gone(desk)
    db.execute("UPDATE desk SET touched = ? WHERE id = ?", (time.time(), desk))
    files = [dict(f) for f in db.execute("SELECT seq, kind, control, at, body, arrived, visible FROM file WHERE desk = ? ORDER BY seq", (desk,))]
    return {"id": desk, "now": datetime.fromisoformat(row["now"]), "claims": json.loads(row["claims"]), "log": json.loads(row["log"]), "files": files}


def _decisions(d: dict) -> list[dict]:
    files = merge([parsed(f["body"]) for f in d["files"]])
    return [decide(c, files, d["now"], limit_days=sample.PAYERS.get(c["payer_id"], ("", None))[1]) for c in d["claims"]]


def _money(d: dict, ids: set[str]) -> str:
    return f"${sum(float(c['charge']) for c in d['claims'] if c['id'] in ids):,.0f}"


def _count(n: int, one: str, many: str = "") -> str:
    return f"{n} {one if n == 1 else many or one + 's'}"


def _days(n: int) -> str:
    return _count(n, "day")


def _say(db: sqlite3.Connection, d: dict, text: str) -> None:
    d["log"] = [*d["log"][-29:], {"at": d["now"].isoformat(timespec="minutes"), "text": text}]
    db.execute("UPDATE desk SET log = ? WHERE id = ?", (json.dumps(d["log"]), d["id"]))


def view(db: sqlite3.Connection, desk: str) -> dict:
    d = _open(db, desk)
    rows = _decisions(d)
    return {"id": desk, "now": d["now"].isoformat(timespec="minutes"), "log": d["log"], "files": d["files"],
            "claims": [{**c, "decision": r, "evidence": sample.EVIDENCE.get(c["id"], {})} for c, r in zip(d["claims"], rows, strict=True)], "sources": sample.SOURCES}


def _insert(db: sqlite3.Connection, now: str, claims: list, log: list) -> str:
    desk = secrets.token_urlsafe(12)
    db.execute("INSERT INTO desk VALUES (?, ?, ?, ?, ?)", (desk, now, json.dumps(claims), json.dumps(log), time.time()))
    db.execute("DELETE FROM desk WHERE id NOT IN (SELECT id FROM desk ORDER BY touched DESC LIMIT ?)", (MAX_DESKS,))
    return desk


@lru_cache(maxsize=1)
def _sample_files() -> list[tuple]:
    out, start, arrived = [], 0, []
    for control, when, came, visible, count in sample.SENT:
        body = build_837([(c, "1", "") for c in sample.CLAIMS[start: start + count]], control, when)
        out.append(("837", f"{control:09d}", when, body, came, visible))
        start += count
        if control == 101:
            at = when + timedelta(minutes=6)
            nine, two = clearing.answers(body, arrived, at, 501)
            out += [("999", f"{control:09d}", at, nine, False, None), ("277CA", f"{control:09d}", at, two, False, None)]
        if came:
            arrived.append(body)
    return out


def new() -> dict:
    claims = json.loads(json.dumps(sample.CLAIMS))
    claims[sample.CHANGED] |= {"cpt": "99215", "charge": "284.00"}
    with work() as db:
        desk = _insert(db, sample.NOW.isoformat(timespec="minutes"), claims, [])
        for f in _sample_files():
            _add(db, desk, *f)
        return view(db, desk)


def restore(snapshot: dict) -> dict:
    """After a restart the page brings its files back, and the same state follows from them."""
    try:
        now = datetime.fromisoformat(snapshot["now"])
        if not sample.NOW <= now <= sample.NOW + timedelta(days=400) or not all(re.fullmatch(r"\d{9}", f["control"]) for f in snapshot["files"]):
            raise ValueError("out of range")
        with work() as db:
            desk = _insert(db, now.isoformat(timespec="minutes"), [_record(c) for c in snapshot["claims"]], [{"at": str(x["at"])[:16], "text": str(x["text"])[:400]} for x in snapshot["log"][-30:]])
            for f in snapshot["files"]:
                if (f["kind"] == "837") != bool(parsed(f["body"]).submissions) or not all(s.facts["charge"] for s in parsed(f["body"]).submissions):
                    raise ValueError("kind")
                _add(db, desk, f["kind"], f["control"], datetime.fromisoformat(f["at"]), f["body"], bool(f["arrived"]), datetime.fromisoformat(f["visible"]) if f["visible"] else None)
            return view(db, desk)
    except (KeyError, TypeError, ValueError, AttributeError, OverflowError, sqlite3.IntegrityError) as e:
        raise Refused("The saved desk could not be read.") from e


def _record(c: dict) -> dict[str, str]:
    base = next(x for x in [*sample.CLAIMS, None] if x is None or x["id"] == c["id"])
    if base is None:
        raise ValueError("unknown claim")
    out = dict(base)
    for k in (*EDITABLE, "dob", "charge"):
        value = str(c[k])
        if not re.fullmatch({**EDITABLE, "dob": EDITABLE["member_dob"]}.get(k, r"\d{1,6}\.\d\d"), value):
            raise ValueError(k)
        if k in ("dob", "member_dob"):
            datetime.strptime(value, "%Y-%m-%d")
        out[k] = value
    return out


def look(desk: str) -> dict:
    with work() as db:
        return view(db, desk)


def ask(desk: str) -> dict:
    """Asks the clearinghouse for each file that has a claim without an answer."""
    with work() as db:
        d = _open(db, desk)
        before = {r["id"]: r for r in _decisions(d)}
        controls = {s["control"] for r in before.values() if r["action"] in ("ask", "wait") for s in r["steps"] if s["state"] in ("silent", "early", "received")}
        for f in [f for f in d["files"] if f["kind"] == "837" and f["control"] in controls]:
            _reply(db, d, f)
        d = _open(db, desk)
        after = {r["id"]: r for r in _decisions(d)}
        was = {i for i, r in before.items() if r["action"] in ("ask", "wait")}
        came = {i for i in was if any(s["state"] in ("accepted", "rejected") for s in after[i]["steps"][-1:])}
        lost = {i for i in was if after[i]["steps"][-1]["state"] == "missing"}
        still = was - came - lost
        parts = [f"Asked for {_count(len(controls), 'file')}."] if controls else ["No file is waiting for an answer."]
        if came:
            taken = {i for i in came if after[i]["steps"][-1]["state"] == "accepted"}
            text = f"{_count(len(came), 'claim')} ({_money(d, came)}) had arrived."
            if len(came) > len(taken):
                text += f" The payer rejected {len(came) - len(taken)} of them."
            if taken:
                text += f" Sending the other {len(taken)} again would have made duplicates." if len(came) > len(taken) else " Sending them again would have made duplicates."
            parts.append(text)
        if lost:
            near = min((after[i]["left"] for i in lost if after[i]["left"] is not None), default=None)
            parts.append(f"{_count(len(lost), 'claim')} ({_money(d, lost)}) never arrived and can go again{f'. The first filing limit is in {_days(near)}' if near is not None else ''}.")
        if still:
            parts.append(f"{_count(len(still), 'claim')} cannot be settled yet.")
        _say(db, d, " ".join(parts))
        return view(db, desk)


def _reply(db: sqlite3.Connection, d: dict, f: dict) -> None:
    now = d["now"]
    if f["arrived"] and f["visible"] and datetime.fromisoformat(f["visible"]) <= now:
        earlier = [x["body"] for x in d["files"] if x["kind"] == "837" and x["arrived"] and x["seq"] < f["seq"]]
        nine, two = clearing.answers(f["body"], earlier, now, 500 + 2 * f["seq"])
        for kind, body in (("999", nine), ("277CA", two)):
            db.execute("DELETE FROM file WHERE desk = ? AND kind = ? AND control = ?", (d["id"], kind, f["control"]))
            _add(db, d["id"], kind, f["control"], now, body)
    else:
        db.execute("DELETE FROM file WHERE desk = ? AND kind = 'lookup' AND control = ?", (d["id"], f["control"]))
        _add(db, d["id"], "lookup", f["control"], now, f"LOOKUP {f['control']} NOT FOUND {now.isoformat(timespec='minutes')}")


def send(desk: str, line: str, ids: list[str] | None = None) -> dict:
    """The file is on record before it leaves. If the reply is lost, the desk knows that it does not know."""
    with work() as db:
        d = _open(db, desk)
        rows = {r["id"]: r for r in _decisions(d)}
        wanted = set(ids) if ids is not None else set(rows)
        go = [c for c in d["claims"] if c["id"] in wanted and rows[c["id"]]["action"] in ("send", "correct")]
        held = len([i for i in wanted if i in rows]) - len(go)
        if not go:
            open_ = sum(rows[i]["action"] in ("ask", "wait") for i in wanted if i in rows)
            _say(db, d, "Nothing was sent. " + (f"{_count(open_, 'claim')} may already be with the payer, so a second copy could be a duplicate." if open_ else "No claim is waiting to go out."))
            return view(db, desk)
        control = max(int(f["control"]) for f in d["files"]) + 1
        body = build_837([(c, rows[c["id"]]["frequency"], rows[c["id"]]["original"]) for c in go], control, d["now"])
        arrived = line != "lost_file"
        _add(db, desk, "837", f"{control:09d}", d["now"], body, arrived, d["now"] if arrived else None)
        text = f"File {control:09d} went out with {_count(len(go), 'claim')} ({_money(d, {c['id'] for c in go})})."
        if line == "answers":
            d = _open(db, desk)
            _reply(db, d, d["files"][-1])
            text += " The clearinghouse answered."
        else:
            text += " The line dropped and no reply came, so nothing in it goes again until the clearinghouse is asked."
        if ids is not None and held:
            text += f" {_count(held, 'chosen claim')} stayed back, because not safe to send."
        _say(db, d, text)
        return view(db, desk)


def move(desk: str, hours: int) -> dict:
    with work() as db:
        d = _open(db, desk)
        now = d["now"] + timedelta(hours=hours)
        if now > sample.NOW + timedelta(days=400):
            raise Refused("The clock is more than a year ahead. Press Reset sample data to start again.")
        db.execute("UPDATE desk SET now = ? WHERE id = ?", (now.isoformat(timespec="minutes"), desk))
        d["now"] = now
        _say(db, d, f"The clock moved on {hours} hours.")
        return view(db, desk)


def change(desk: str, claim: str, field: str, value: str) -> dict:
    value = value.strip().upper() if field not in ("relation",) else value.strip()
    if field not in EDITABLE:
        raise Refused("This field cannot be changed here.")
    if not re.fullmatch(EDITABLE[field], value):
        raise Refused({"member_id": "A member ID has 2 to 20 letters and digits.", "member_dob": "Write the date as YYYY-MM-DD.", "dx": "Write the ICD-10 code without the point, 3 to 7 characters.",
                       "cpt": "A procedure code has 5 characters.", "relation": "Choose self or dependent."}[field])
    if field == "member_dob":
        try:
            datetime.strptime(value, "%Y-%m-%d")
        except ValueError as e:
            raise Refused("There is no such date.") from e
    with work() as db:
        d = _open(db, desk)
        c = next((c for c in d["claims"] if c["id"] == claim), None)
        if not c:
            raise Refused("This claim is not on the desk.")
        old, own = c[field], c["relation"] == "self" and c["dob"] == c["member_dob"]
        c[field] = value
        if field == "member_dob" and own:
            c["dob"] = value
        db.execute("UPDATE desk SET claims = ? WHERE id = ?", (json.dumps(d["claims"]), desk))
        if old != value:
            _say(db, d, f"{claim}: {NAMES[field]} changed from {old} to {value}.")
        return view(db, desk)


def claim_of(desk: str, claim: str) -> tuple[dict, dict]:
    with work() as db:
        d = _open(db, desk)
        for c, r in zip(d["claims"], _decisions(d), strict=True):
            if c["id"] == claim:
                return c, r
    raise Refused("This claim is not on the desk.")


def split(text: str) -> list[str]:
    """Cuts one paste into files."""
    return [p for p in re.split(r"(?=^ISA)|(?=^LOOKUP )", text.replace("\r\n", "\n"), flags=re.MULTILINE) if p.strip()]


def own(text: str, now: datetime, limit_days: int) -> dict:
    """The same rule on files that a reader pastes. Nothing is stored."""
    parts, files = split(text), []
    if len(parts) > MAX_FILES:
        raise Refused(f"More than {MAX_FILES} files. Check them in parts.")
    if not parts:
        raise Refused("There is no file here. An X12 file starts with ISA.")
    for i, p in enumerate(parts, 1):
        try:
            files.append(read(p.strip()))
        except FileError as e:
            raise Refused(f"File {i}: {e}") from e
    every = merge(files)
    last = {s.claim: s for s in sorted(every.submissions, key=lambda s: s.at)}
    if not last:
        raise Refused("There is no 837 among these files, so there are no claims to decide on.")
    if len(last) > 500:
        raise Refused("More than 500 claims. Check them in parts.")
    rows = [{"id": i, "patient": s.facts.get("patient", ""), "payer": s.facts.get("payer", ""), "charge": s.facts["charge"],
             "decision": decide({"id": i, **s.facts}, every, now, limit_days=limit_days, checks=False)} for i, s in last.items()]
    loose = len({o.claim for o in every.outcomes} - set(last))
    return {"claims": rows, "files": len(parts), "loose": loose}
