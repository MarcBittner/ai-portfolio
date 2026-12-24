"""What one harvest may change in the live catalog. Pure functions: no clock, no database, no network."""

import hashlib
import json
import re
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass, field
from datetime import date
from heapq import nlargest

ACCESS = ["public", "restricted public", "non-public"]
PUBLISHABLE = {"add", "update", "rekey", "retire"}
AUTO, ASK, LEAD, SHOWN = 80, 50, 15, 5


@dataclass(frozen=True)
class Policy:
    nights: int = 2
    limit_percent: float = 10


@dataclass
class Record:
    catalog_id: str
    key: str
    body: dict
    aliases: list = field(default_factory=list)
    state: str = "live"
    links: int = 0

    @property
    def access(self):
        return access_of(self.body) or "non-public"


@dataclass(frozen=True)
class Evidence:
    declared: int | None
    received: int
    complete: bool


def digest(value) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()[:16]


def key_of(row) -> str | None:
    key = row.get("identifier") if isinstance(row, dict) else None
    return key.strip() if isinstance(key, str) and key.strip() else None


def access_of(body) -> str | None:
    level = body.get("accessLevel")
    level = " ".join(level.lower().split()) if isinstance(level, str) else None
    return level if level in ACCESS else None


def content(body) -> dict:
    return {k: v for k, v in body.items() if k != "identifier"}


def doi_of(body) -> str | None:
    for name in ("identifier", "landingPage"):
        value = body.get(name)
        found = re.search(r"10\.\d{4,9}/[^\s?#]+", value) if isinstance(value, str) else None
        if found:
            return found.group().rstrip("/.,").lower()
    return None


def evidence(incoming, declared, withdrawn=()) -> Evidence:
    """Counts distinct identifiers, so a row delivered twice cannot hide one that was skipped."""
    received = len({k for k in map(key_of, incoming) if k} | set(withdrawn))
    return Evidence(declared, received, declared is not None and received >= declared)


# --- validation: the DCAT-US 1.1 fields a catalog record cannot go without ---

def _text(value) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _date(value) -> bool:
    if not isinstance(value, str):
        return False
    if re.fullmatch(r"R/P(\d+(\.\d+)?[YMWD])+|R/PT\d+[HMS]", value):
        return True
    m = re.fullmatch(r"(\d{4})(?:-(\d\d)(?:-(\d\d)(?:T\d\d:\d\d(:\d\d(\.\d+)?)?(Z|[+-]\d\d:?\d\d)?)?)?)?", value)
    if not m:
        return False
    try:
        date(int(m[1]), int(m[2] or 1), int(m[3] or 1))
    except ValueError:
        return False
    return True


def _codes(value, pattern) -> bool:
    return isinstance(value, list) and bool(value) and all(
        isinstance(v, str) and re.fullmatch(pattern, v) for v in value)


def _distribution(value) -> str | None:
    if not isinstance(value, list) or not all(isinstance(d, dict) for d in value):
        return "must be a list of files or services"
    for n, d in enumerate(value, 1):
        for name in ("downloadURL", "accessURL"):
            if name in d and not (_text(d[name]) and re.match(r"https?://", d[name])):
                return f"entry {n}: {name} is not a web address"
        if "downloadURL" in d and not _text(d.get("mediaType")):
            return f"entry {n}: downloadURL without a mediaType"
    return None


def _day(value) -> str:
    """The date part, as far as it goes: a year, a month or a day. Empty for a repeating interval."""
    found = re.match(r"\d{4}(-\d\d){0,2}", value) if isinstance(value, str) else None
    return found.group() if found else ""


def validate(body) -> list[dict]:
    out = []

    def need(name, ok, problem):
        if not ok:
            out.append({"field": name, "problem": problem})

    publisher, contact, keywords = body.get("publisher"), body.get("contactPoint"), body.get("keyword")
    need("title", _text(body.get("title")), "is missing or empty")
    need("description", _text(body.get("description")), "is missing or empty")
    need("keyword", isinstance(keywords, list) and keywords and all(map(_text, keywords)), "needs at least one keyword")
    need("modified", _date(body.get("modified")), "is not an ISO 8601 date")
    need("publisher", isinstance(publisher, dict) and _text(publisher.get("name")), "has no name")
    email = contact.get("hasEmail") if isinstance(contact, dict) else None
    need("contactPoint", isinstance(contact, dict) and _text(contact.get("fn")) and isinstance(email, str)
         and re.fullmatch(r"mailto:[^@\s]+@[^@\s]+", email), "needs a name (fn) and hasEmail as mailto:")
    need("accessLevel", access_of(body), f"must be one of: {', '.join(ACCESS)}")
    if access_of(body) in ACCESS[1:]:
        need("rights", _text(body.get("rights")), "must explain why access is limited")
    need("bureauCode", _codes(body.get("bureauCode"), r"\d{3}:\d{2}"), "must look like 900:00")
    need("programCode", _codes(body.get("programCode"), r"\d{3}:\d{3}"), "must look like 900:001")
    if "distribution" in body:
        problem = _distribution(body["distribution"])
        need("distribution", problem is None, problem)
    return out


# --- is this new identifier a dataset we already have? ---

def _tokens(body) -> frozenset:
    title = body.get("title")
    words = re.findall(r"\w+", title.lower()) if isinstance(title, str) else []
    return frozenset(words) - {"the", "a", "an", "of", "and", "for", "in", "from", "by"}


def _files(body) -> frozenset:
    dist = body.get("distribution")
    urls = [d.get("downloadURL") for d in dist if isinstance(d, dict)] if isinstance(dist, list) else []
    return frozenset(u.split("?")[0].rsplit("/", 1)[-1].lower() for u in urls if isinstance(u, str)) - {""}


def _traits(body):
    return doi_of(body), _tokens(body), _files(body), body.get("temporal"), body.get("spatial")


def _score(a, b) -> tuple[int, list[str]]:
    (doi_a, words_a, files_a, time_a, area_a), (doi_b, words_b, files_b, time_b, area_b) = a, b
    if doi_a and doi_b:
        return (100, ["same DOI"]) if doi_a == doi_b else (0, ["different DOI"])
    if not words_a & words_b:
        return 0, ["no title word in common"]
    alike = len(words_a & words_b) / len(words_a | words_b)
    score, why = 55 * alike, [f"titles share {alike:.0%} of their words"]
    for points, same, name in ((25, files_a & files_b, "file name"), (10, time_a and time_a == time_b, "period"),
                               (10, area_a and area_a == area_b, "area")):
        score += points if same else 0
        why.append(f"{'same' if same else 'different'} {name}")
    if {w for w in words_a if re.search(r"\d", w)} != {w for w in words_b if re.search(r"\d", w)}:
        score = min(score, AUTO - 1)
        why.append("the number in the title differs")
    return round(score), why


def similarity(a, b) -> tuple[int, list[str]]:
    return _score(_traits(a), _traits(b))


# --- the plan ---

def changes(old, new) -> list[dict]:
    return [{"field": k, "old": old.get(k), "new": new.get(k)}
            for k in sorted((old.keys() | new.keys()) - {"identifier"}) if old.get(k) != new.get(k)]


def _title(body, fallback=""):
    title = body.get("title") if isinstance(body, dict) else None
    return title if _text(title) else fallback


def _rows(incoming):
    """Rows by identifier; copies that disagree are kept together so that neither wins by order."""
    rows, nameless = {}, []
    for n, row in enumerate(incoming, 1):
        key = key_of(row)
        if key is None:
            nameless.append((n, row))
        elif row not in rows.setdefault(key, []):
            rows[key].append(row)
    return rows, nameless


def make_plan(records, incoming, ev, *, withdrawn=(), misses=None, others=None, policy=None, decisions=None):
    misses, others, decisions = misses or {}, others or {}, decisions or {}
    policy = policy or Policy()
    withdrawn = set(withdrawn)
    rows, nameless = _rows(incoming)
    rows = {k: v for k, v in rows.items() if k not in withdrawn}
    items, questions = [], []

    def emit(action, why, rec=None, key=None, body=None, **extra):
        shown = body or (rec.body if rec else {})
        items.append({
            "action": action, "why": why, "catalog_id": rec.catalog_id if rec else None,
            "key": rec.key if rec else key, "new_key": key if rec and key != rec.key else None,
            "title": _title(shown, _title(rec.body) if rec else key or "Row without a title"),
            "links": rec.links if rec else 0, "access": access_of(shown), "body": body,
            "live_hash": digest([rec.key, rec.body]) if rec else None, "changes": [], "question": None,
        } | extra)
        return items[-1]

    def ask(kind, subject, text, options, note=False, **extra):
        qid = f"{kind}:{digest(subject)}"
        answer = decisions.get(qid)
        q = {"id": qid, "kind": kind, "text": text, "options": options, "needs_note": note, "answer": answer} | extra
        questions.append(q)
        return qid, answer

    def settle(rec, key, body, how=""):
        """One known dataset meets the row that belongs to it."""
        new_level, was_live = access_of(body), rec.state == "live"
        if was_live and new_level and ACCESS.index(new_level) > ACCESS.index(rec.access):
            emit("takedown", f"The source now says {new_level}. Closing access never waits for a review.", rec, key,
                 access=new_level)
            return
        problems = validate(body)
        if problems:
            emit("reject", "Not published: " + "; ".join(f"{p['field']} {p['problem']}" for p in problems)
                 + (". The last good version stays." if was_live else "."), rec, key, problems=problems)
            return
        old, new = _day(rec.body.get("modified")), _day(body["modified"])
        both = min(len(old), len(new))  # "2031" does not come before "2031-04-02"
        if was_live and new[:both] < old[:both]:
            emit("older", f"The source sent a copy from {new}; the live one is from {old}.", rec, key)
            return
        diff = changes(rec.body, body)
        approved = ""
        if ACCESS.index(new_level) < ACCESS.index(rec.access):
            qid, answer = ask(
                "access", [rec.catalog_id, rec.access, body],
                f"“{_title(body)}” is {rec.access} today. This harvest would make it {new_level}. Is that approved?",
                [{"value": "allow", "label": f"Approve {new_level}"}, {"value": "keep", "label": "Keep it closed"}],
                note=True, catalog_id=rec.catalog_id)
            if answer != "allow":
                emit("kept" if answer else "ask", f"Stays {rec.access}" + (" by your answer." if answer else
                     " until someone approves the wider access."), rec, key, question=qid, access=rec.access)
                return
            approved = " Wider access approved."
        if not was_live:
            emit("add", "Listed again at its old address." + approved, rec, key, body, changes=diff)
        elif key != rec.key:
            emit("rekey", f"New identifier, same dataset: {how}. The page and its links stay." + approved, rec, key,
                 body, changes=diff)
        elif diff:
            emit("update", "Changed: " + ", ".join(c["field"] for c in diff) + "." + approved, rec, key, body,
                 changes=diff)
        else:
            emit("same", "No change.", rec, key)

    current = {r.key: r for r in records}
    former = {a: r for r in records for a in r.aliases if a not in current}
    seen, fresh = set(), {}

    for key, copies in rows.items():
        rec = current.get(key)
        if len(copies) > 1:
            levels = [access_of(b) for b in copies]
            strictest = max((ACCESS.index(v) for v in levels if v), default=0)
            earlier = former.get(key)
            if not rec and earlier and earlier.key not in rows and earlier.catalog_id not in seen:
                rec = earlier
            if rec:
                seen.add(rec.catalog_id)
            if rec and rec.state == "live" and strictest > ACCESS.index(rec.access):
                emit("takedown", f"One of {len(copies)} copies says {ACCESS[strictest]}. The strictest copy counts.",
                     rec, key, access=ACCESS[strictest])
            else:
                emit("reject", f"The identifier came {len(copies)} times with different content.", rec, key,
                     problems=[{"field": "identifier", "problem": f"is used by {len(copies)} different records"}])
        elif rec:
            seen.add(rec.catalog_id)
            settle(rec, key, copies[0])
        else:
            fresh[key] = copies[0]

    for key in list(fresh):
        rec = former.get(key)
        if rec is None:
            continue
        body = fresh.pop(key)
        if rec.catalog_id in seen or rec.key in withdrawn:
            emit("duplicate", f"An earlier identifier of {rec.catalog_id}, which has its own row.", key=key, body=body)
        else:
            seen.add(rec.catalog_id)
            settle(rec, key, body, "it carried this identifier before")

    present_dois = {doi_of(r.body): r for r in records if r.catalog_id in seen} | {
        doi_of(r.body): r for r in records if r.state == "live" and r.key in withdrawn}
    for key in list(fresh):
        doi = doi_of(fresh[key])
        if doi and (doi in others or doi in present_dois):
            where = others[doi] if doi in others else f"this source as {present_dois[doi].key}"
            emit("duplicate", f"DOI {doi} is already listed from {where}.", key=key, body=fresh.pop(key))

    absent = [r for r in records if r.catalog_id not in seen and r.key not in withdrawn]
    by_doi = defaultdict(lambda: ([], []))
    for r in absent:
        by_doi[doi_of(r.body)][0].append(r)
    for key, body in fresh.items():
        by_doi[doi_of(body)][1].append(key)
    for doi, (olds, keys) in by_doi.items():
        if doi and len(olds) == len(keys) == 1:
            seen.add(olds[0].catalog_id)
            settle(olds[0], keys[0], fresh.pop(keys[0]), "same DOI")

    absent = sorted((r for r in absent if r.catalog_id not in seen and r.state == "live"), key=lambda r: r.catalog_id)
    traits = {key: _traits(body) for key, body in fresh.items()}
    scores = defaultdict(dict)
    for r in absent:
        mine = _traits(r.body)
        for key in fresh:
            score, why = _score(mine, traits[key])
            if score >= ASK:
                scores[r.catalog_id][key] = (score, why)

    if not ev.complete:
        likely = {key for found in scores.values() for key in found}
        for key in sorted(likely):
            emit("wait", "Looks like a dataset this read did not reach. It waits for a complete read.", key=key,
                 body=fresh.pop(key))
        scores.clear()

    by_key = defaultdict(list)
    for found in scores.values():
        for key, (score, _) in found.items():
            by_key[key].append(score)
    best_old = {cid: nlargest(2, (s for s, _ in found.values())) for cid, found in scores.items()}
    best_new = {key: nlargest(2, found) for key, found in by_key.items()}

    def clear_winner(cid, key):
        top = scores[cid][key][0]
        return top >= AUTO and all(
            best[0] == top and (len(best) < 2 or top - best[1] >= LEAD) for best in (best_old[cid], best_new[key]))

    for rec in absent:
        for key in list(scores.get(rec.catalog_id, ())):
            if key in fresh and clear_winner(rec.catalog_id, key):
                seen.add(rec.catalog_id)
                settle(rec, key, fresh.pop(key), ", ".join(scores[rec.catalog_id][key][1]))
                break
    pending, taken = set(), set()
    marks = {key: digest(body) for key, body in fresh.items()}
    for rec in absent:
        found = {k: v for k, v in scores.get(rec.catalog_id, {}).items() if k in fresh}
        if rec.catalog_id in seen or not found:
            continue
        ranked = sorted(found, key=lambda k: (-found[k][0], k))
        options = [{
            "value": f"same:{k}", "label": f"Same as {k}", "title": _title(fresh[k], k),
            "detail": f"{found[k][0]} of 100: " + ", ".join(found[k][1]), "access": access_of(fresh[k]),
            "changes": changes(rec.body, fresh[k]), "taken": k in taken,
        } for k in ranked[:SHOWN]]
        options.append({"value": "none", "label": "None of these", "detail": "The old dataset counts as missing, "
                        "each candidate becomes a new page."})
        stricter = any(ACCESS.index(access_of(fresh[k]) or "public") > ACCESS.index(rec.access) for k in ranked)
        qid, answer = ask(
            "match", [rec.catalog_id, {k: marks[k] for k in ranked}],
            f"“{_title(rec.body)}” ({rec.key}) is gone. Is it one of these new records?"
            + (f" The {SHOWN} closest of {len(ranked)} are shown." if len(ranked) > SHOWN else "")
            + (" One of them is more restricted than the live page, so answer this first." if stricter else ""),
            options, catalog_id=rec.catalog_id)
        chosen = answer[5:] if answer and answer.startswith("same:") else None
        if chosen in found and chosen not in taken:
            taken.add(chosen)
            seen.add(rec.catalog_id)
            settle(rec, chosen, fresh[chosen], "confirmed by you")
        elif answer != "none":
            seen.add(rec.catalog_id)
            pending |= set(ranked)
            questions[-1]["answer"] = None
            emit("ask", "Stays live until someone says which new record it is.", rec, rec.key, question=qid)

    for key, body in fresh.items():
        if key in taken or key in pending:
            continue
        problems = validate(body)
        if problems:
            emit("reject", "Not published: " + "; ".join(f"{p['field']} {p['problem']}" for p in problems) + ".",
                 key=key, body=body, problems=problems)
        else:
            emit("add", "New dataset.", key=key, body=body)
    for n, row in nameless:
        emit("reject", f"Row {n} has no usable identifier.", key=f"row {n}", body=row if isinstance(row, dict) else None,
             problems=[{"field": "identifier", "problem": "is missing or not text"}])

    leaving = []
    for rec in records:
        if rec.state != "live" or rec.catalog_id in seen:
            continue
        nights = misses.get(rec.key, 1)
        if rec.key in withdrawn:
            leaving.append((rec, "The source marked it as withdrawn."))
        elif not ev.complete:
            emit("unread", "Not in this read, and the read was not complete. It stays.", rec, rec.key)
        elif nights < policy.nights:
            emit("missing", f"Missing from a complete read: night {nights} of {policy.nights}. It stays for now.",
                 rec, rec.key)
        else:
            leaving.append((rec, f"Missing from {nights} complete reads in a row."))
    total = sum(r.state == "live" for r in records)
    qid = answer = None
    if leaving and 100 * len(leaving) / total > policy.limit_percent:
        qid, answer = ask(
            "mass", sorted(r.catalog_id for r, _ in leaving),
            f"{len(leaving)} of {total} datasets would leave the catalog. That is over the {policy.limit_percent:g}% "
            "limit for one night. Did the source team mean this?",
            [{"value": "allow", "label": f"Remove all {len(leaving)}"}, {"value": "keep", "label": "Keep them live"}],
            note=True, catalog_id=None)
    for rec, why in leaving:
        action = "retire" if qid is None or answer == "allow" else "kept" if answer else "ask"
        emit(action, why if action == "retire" else why + (" Kept by your answer." if answer else " Over the limit."),
             rec, rec.key, question=qid)

    rank = ["takedown", "ask", "reject", "duplicate", "older", "wait", "retire", "missing", "rekey", "update", "add",
            "kept", "unread", "same"]
    items.sort(key=lambda i: (rank.index(i["action"]), i["key"] or ""))
    core = [[i["action"], i["catalog_id"], i["key"], i["new_key"], i["body"], i["live_hash"]] for i in items]
    return {
        "items": items, "questions": questions, "counts": dict(Counter(i["action"] for i in items)),
        "publishable": sum(i["action"] in PUBLISHABLE for i in items), "evidence": asdict(ev),
        "fingerprint": digest([core, asdict(policy), asdict(ev), sorted(decisions.items())]),
    }


def plain_sync(records, incoming) -> dict:
    """The usual upsert-and-delete: whatever is not in tonight's file is removed."""
    live_rows = {r.key: r for r in records if r.state == "live"}
    closed_dois = {doi_of(r.body) for r in live_rows.values() if r.access == "non-public"} - {None}
    rows = {key_of(row): row for row in incoming if key_of(row)}
    gone = [r for k, r in live_rows.items() if k not in rows]
    opened = sum(
        access_of(b) in ACCESS[:2] and (live_rows[k].access == "non-public" if k in live_rows
                                       else doi_of(b) in closed_dois) for k, b in rows.items())
    updated = [live_rows[k].catalog_id for k, b in rows.items()
               if k in live_rows and content(b) != content(live_rows[k].body)]
    return {
        "added": sum(k not in live_rows for k in rows), "updated": len(updated), "updated_ids": updated,
        "removed": len(gone), "links": sum(r.links for r in gone if r.access != "non-public"), "opened": opened,
        "removed_ids": [r.catalog_id for r in gone],
    }
