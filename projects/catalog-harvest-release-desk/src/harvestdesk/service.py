"""What the desk does: harvest, plan, answer, publish, undo, look up, and check a visitor's own file."""

import json
import math

from . import connectors, samples, store
from .rules import Policy, Record, doi_of, evidence, key_of, make_plan, plain_sync

MAX_ROWS, MAX_TEXT = 500, 1_000_000
NEEDS_NOTE = "Write down who approved it, or the ticket number."


class Refused(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status, self.message = status, message


def _known(source):
    if source not in samples.SOURCES:
        raise Refused(404, "There is no such source.")


def _policy(db) -> Policy:
    row = db.execute("SELECT * FROM policy").fetchone()
    return Policy(row["nights"], row["limit_percent"])


def _plan(db, source):
    got, recs = store.harvest(db, source, samples.TONIGHT), store.records(db, source)
    ev = evidence(got["rows"], got["declared"], got["withdrawn"])
    answers = {r["question_id"]: r["answer"] for r in
               db.execute("SELECT * FROM decision WHERE source_id = ?", (source,))}
    plan = make_plan(recs, got["rows"], ev, withdrawn=got["withdrawn"], misses=store.misses(db, source),
                     others=store.dois_elsewhere(db, source), policy=_policy(db), decisions=answers)
    for item in plan["items"]:
        reason = got["withdrawn"].get(item["key"])
        if reason:
            item["why"] = f"The source marked it as withdrawn: {reason}."
    return plan, plain_sync(recs, got["rows"]), got, recs


def _close_access(db, source):
    """Restrictions go out on their own, before anyone reviews the rest."""
    items = [i for i in _plan(db, source)[0]["items"] if i["action"] == "takedown"]
    if items:
        store.apply(db, source, items, True, "Applied during the harvest, without a review")


def _harvest(db, source, fault=None):
    earlier = store.harvest(db, source, samples.TONIGHT)
    if source == "earth":
        rows = samples.build()["earth"][1]
        read = connectors.read_api(connectors.paged_api(rows, fault), earlier and not fault and earlier["resume"])
    elif source == "planetary":
        read = connectors.read_drop(store.folder() / "bucket/planetary" / samples.TONIGHT, fault)
    else:
        read = connectors.read_database(store.folder() / "challenges.db", fault)
    ev = evidence(read.rows, read.declared, read.withdrawn)
    store.save_harvest(db, source, samples.TONIGHT, read, ev.complete)
    _close_access(db, source)


def start():
    with store.LOCK:
        store.reset()
        with store.transaction() as db:
            for source in samples.SOURCES:
                _harvest(db, source, "empty_page" if source == "earth" else None)


def _count(n, word="dataset"):
    return f"{n} {word}{'' if n == 1 else 's'}"


def _deleted(n):
    return f"{_count(n)} look{'s' if n == 1 else ''} deleted."


def verdict(plan, plain, problem) -> dict:
    c, ev, open_ = plan["counts"], plan["evidence"], sum(q["answer"] is None for q in plan["questions"])
    ready, asked = plan["publishable"], f"{_count(open_, 'question')} for you." if open_ else ""
    if not ev["complete"]:
        head = f"{_deleted(plain['removed'])} The read was cut short." if plain["removed"] else \
            "The read was not complete."
        total = ev["declared"] if ev["declared"] is not None else "an unknown number"
        why = f"{ev['received']} of {total} records arrived" + (f": {problem}" if problem else "") + "."
        text = f"{why} Nothing is removed until a complete read says so."
        status = "Read cut short"
    elif c.get("rekey") or any(q["kind"] == "match" for q in plan["questions"]):
        most = c.get("rekey", 0) * 2 > plain["removed"]
        head = _deleted(plain["removed"]) + " " + (
            "Most only changed identifier." if most else "Check before you agree.")
        text = f"{_count(c.get('rekey', 0))} matched to the new identifiers, so pages and links stay. {asked}"
        status = "Needs an answer" if open_ else "Ready"
    elif ready or open_:
        head = f"{_count(ready, 'change')} ready to publish." if ready else "Nothing goes out before you answer."
        text = f"The read was complete. {asked}"
        status = "Needs an answer" if open_ else "Ready"
    else:
        head, text, status = "Nothing left to publish.", "The catalog matches what may go out tonight.", "Up to date"
    held = sum(c.get(a, 0) for a in ("reject", "older", "duplicate"))
    if held:
        text += f" {_count(held, 'record')} held for the source team to fix."
    return {"head": head, "text": text.replace("  ", " ").strip(), "status": status}


def note_to_source(plan, name, problem, night=samples.TONIGHT) -> str:
    """Plain text the source team can act on without opening this desk."""
    lines = []
    ev = plan["evidence"]
    if not ev["complete"]:
        lines.append(f"- The read was not complete: {ev['received']} of {ev['declared']} records arrived"
                     + (f"; {problem}." if problem else "."))
    lines += [f"- {i['new_key'] or i['key']}: {i['why']}" for i in plan["items"]
              if i["action"] in ("reject", "older", "duplicate")]
    lines += [f"- {i['key']}: {i['why']} If you removed it on purpose, mark it as withdrawn." for i in plan["items"]
              if i["action"] == "missing"]
    if not lines:
        return ""
    return "\n".join([f"To: {name}", f"About: catalog harvest of {night}", "",
                      "These need a fix on your side. None of the rows below was published.", "", *lines])


def _public(plan) -> dict:
    keep = [{k: v for k, v in i.items() if k not in ("body", "live_hash")} for i in plan["items"]]
    return plan | {"items": keep}


def _ours(plan) -> dict:
    c = plan["counts"]
    gone = [i for i in plan["items"] if i["action"] == "retire"]
    return {"added": c.get("add", 0), "updated": c.get("update", 0) + c.get("rekey", 0), "removed": len(gone),
            "links": sum(i["links"] for i in gone if i["access"] != "non-public"), "opened": 0}


def board() -> dict:
    with store.transaction() as db:
        rows = []
        for sid, (name, connector) in samples.SOURCES.items():
            plan, plain, got, _ = _plan(db, sid)
            rows.append({
                "id": sid, "name": name, "connector": connector, "evidence": plan["evidence"],
                "plain_removes": plain["removed"], "desk_removes": plan["counts"].get("retire", 0),
                "open": sum(q["answer"] is None for q in plan["questions"]), "ready": plan["publishable"],
                "status": verdict(plan, plain, got["problem"])["status"]})
        releases = [dict(r) | {"source": samples.SOURCES[r["source_id"]][0]} for r in
                    db.execute("SELECT * FROM release ORDER BY id DESC LIMIT 12")]
        p = _policy(db)
        return {"night": samples.TONIGHT, "sources": rows, "releases": releases,
                "policy": {"nights": p.nights, "limit_percent": p.limit_percent}}


def _detail(db, source) -> dict:
    plan, plain, got, _ = _plan(db, source)
    notes = {r["question_id"]: r["note"] for r in
             db.execute("SELECT * FROM decision WHERE source_id = ?", (source,))}
    for q in plan["questions"]:
        q["note"] = notes.get(q["id"], "")
    name, connector = samples.SOURCES[source]
    return _public(plan) | {
        "id": source, "name": name, "connector": connector, "plain": plain, "desk": _ours(plan), "log": got["log"],
        "verdict": verdict(plan, plain, got["problem"]), "faults": connectors.FAULTS[source],
        "note": note_to_source(plan, name, got["problem"]), "can_resume": bool(got["resume"])}


def detail(source) -> dict:
    _known(source)
    with store.transaction() as db:
        return _detail(db, source)


def harvest_again(source, fault=None) -> dict:
    _known(source)
    if fault and fault not in connectors.FAULTS[source]:
        raise Refused(422, "This source has no such fault.")
    with store.transaction() as db:
        _harvest(db, source, fault)
        return _detail(db, source)


def _check_answer(questions, question_id, answer, note):
    q = next((q for q in questions if q["id"] == question_id), None)
    if q is None:
        raise Refused(409, "This question is no longer open: the harvest or the catalog changed. Look again.")
    if answer is None:
        return
    option = next((o for o in q["options"] if o["value"] == answer), None)
    if option is None:
        raise Refused(422, "That is not one of the answers.")
    if option.get("taken") and q["answer"] != answer:
        raise Refused(409, "Another dataset already took this record. Change that answer first.")
    if q["needs_note"] and answer == "allow" and not note.strip():
        raise Refused(422, NEEDS_NOTE)


def answer(source, question_id, choice, note="") -> dict:
    _known(source)
    with store.transaction() as db:
        _check_answer(_plan(db, source)[0]["questions"], question_id, choice, note)
        db.execute("DELETE FROM decision WHERE source_id = ? AND question_id = ?", (source, question_id))
        if choice is not None:
            db.execute("INSERT INTO decision VALUES (?,?,?,?)", (source, question_id, choice, note.strip()))
        _close_access(db, source)
        return _detail(db, source)


def publish(source, fingerprint) -> dict:
    _known(source)
    with store.transaction() as db:
        plan = _plan(db, source)[0]
        if plan["fingerprint"] != fingerprint:
            raise Refused(409, "Something changed since you opened this plan, so nothing was published. "
                               "The current plan is shown now.")
        items = [i for i in plan["items"] if i["action"] in store.LABELS]
        if not items:
            raise Refused(409, "There is nothing to publish for this source.")
        used = {i["question"] for i in items if i["question"]} | {
            q["id"] for q in plan["questions"] if q["answer"] and q["answer"] != "keep"}
        notes = [r["note"] for r in db.execute("SELECT * FROM decision WHERE source_id = ?", (source,))
                 if r["question_id"] in used and r["note"]]
        store.apply(db, source, items, False, "; ".join(notes))
        _close_access(db, source)
        return _detail(db, source)


def undo(release_id) -> dict:
    with store.transaction() as db:
        row = db.execute("SELECT * FROM release WHERE id = ?", (release_id,)).fetchone()
        if row is None:
            raise Refused(404, "There is no such release. The sample data may have been reset.")
        if row["automatic"]:
            raise Refused(409, "A restriction cannot be undone here. Opening access needs an approval.")
        if row["undone"]:
            raise Refused(409, "This release was already undone.")
        restored, skipped = store.undo(db, release_id)
        if not restored:
            raise Refused(409, "Every dataset in this release was changed later, so nothing was put back.")
        _close_access(db, row["source_id"])
        return {"restored": restored, "skipped": skipped, "source": row["source_id"]}


def set_policy(nights, limit_percent):
    with store.transaction() as db:
        db.execute("UPDATE policy SET nights = ?, limit_percent = ?", (nights, limit_percent))


def resolve(text) -> dict:
    text = text.strip()
    with store.transaction() as db:
        row = db.execute("""SELECT r.*, s.name FROM record r JOIN source s ON s.id = r.source_id
                            LEFT JOIN alias a ON a.catalog_id = r.catalog_id
                            WHERE r.catalog_id = ? OR r.source_key = ? OR a.old_key = ? LIMIT 1""",
                         (text, text, text)).fetchone()
        doi = doi_of({"identifier": text})
        if row is None and doi:
            row = next((r for r in db.execute("SELECT r.*, s.name FROM record r JOIN source s ON s.id = r.source_id")
                        if doi_of(json.loads(r["body"])) == doi), None)
        if row is None:
            raise Refused(404, f"No dataset was ever listed under “{text[:80]}”.")
        img = store.image(db, row["catalog_id"])
        shown = "Withdrawn. No longer listed, but its identifiers still find it here." if row["state"] == "retired" else {
            "public": "Listed on the public catalog.",
            "restricted public": "Listed, without its files.",
            "non-public": "Not on the public catalog."}[row["access"]]
        return {"catalog_id": row["catalog_id"], "title": img["body"]["title"], "source": row["name"],
                "identifier": row["source_key"], "earlier": img["aliases"], "state": shown, "access": row["access"]}


def data_json() -> dict:
    """The public DCAT-US listing. It carries the catalog's own identifier, so a source renaming never leaks out."""
    out = []
    with store.transaction() as db:
        for r in db.execute("""SELECT * FROM record WHERE state = 'live' AND access <> 'non-public'
                               ORDER BY source_id, catalog_id"""):
            body = json.loads(r["body"]) | {"identifier": r["catalog_id"], "@type": "dcat:Dataset"}
            if r["access"] != "public":
                body.pop("distribution", None)
            out.append(body)
    return {"@context": "https://project-open-data.cio.gov/v1.1/schema/catalog.jsonld", "@type": "dcat:Catalog",
            "conformsTo": "https://project-open-data.cio.gov/v1.1/schema", "dataset": out}


def live_file(source) -> dict:
    _known(source)
    with store.transaction() as db:
        return {"dataset": [r.body for r in store.records(db, source) if r.state == "live"]}


# --- a visitor's own file: planned in memory, never stored ---

def parse_catalog(text, name) -> list:
    def refuse(_):
        raise ValueError("not a finite number")

    def finite(number):
        value = float(number)
        return value if math.isfinite(value) else refuse(number)

    try:
        data = json.loads(text, parse_constant=refuse, parse_float=finite)
        json.dumps(data, ensure_ascii=False).encode()
    except json.JSONDecodeError as e:
        raise Refused(422, f"{name}: not valid JSON at line {e.lineno}, column {e.colno}.") from None
    except (ValueError, RecursionError):
        raise Refused(422, f"{name}: this JSON cannot be read safely.") from None
    rows = data.get("dataset") if isinstance(data, dict) else data
    if not isinstance(rows, list):
        raise Refused(422, f"{name}: expected a data.json file with a “dataset” list, or a plain list of datasets.")
    if len(rows) > MAX_ROWS:
        raise Refused(422, f"{name}: at most {MAX_ROWS} datasets, this has {len(rows)}.")
    return rows


def check(before, after, declared, nights=2, limit_percent=10, missed=0, answers=None, notes=None) -> dict:
    old, new = parse_catalog(before, "Live now"), parse_catalog(after, "New harvest")
    keys = [key_of(r) for r in old]
    if None in keys or len(set(keys)) < len(keys):
        raise Refused(422, "Live now: every dataset needs its own identifier.")
    recs = [Record(store.new_id("own", k), k, r) for k, r in zip(keys, old, strict=True)]
    ev = evidence(new, declared)
    plan = make_plan(recs, new, ev, misses={k: missed + 1 for k in keys}, policy=Policy(nights, limit_percent),
                     decisions=answers or {})
    for q in plan["questions"]:
        q["note"] = (notes or {}).get(q["id"], "").strip()
        if q["needs_note"] and q["answer"] == "allow" and not q["note"]:
            raise Refused(422, NEEDS_NOTE)
    plain = plain_sync(recs, new)
    return _public(plan) | {"plain": plain, "desk": _ours(plan), "verdict": verdict(plan, plain, ""), "id": "own",
                            "note": note_to_source(plan, "Source team", "", "your own file"),
                            "log": [], "name": "Your own file"}


