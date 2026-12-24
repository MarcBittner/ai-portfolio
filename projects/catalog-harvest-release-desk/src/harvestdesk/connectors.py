"""Three source systems and the code that reads them. Each read reports what it got and what it can prove."""

import asyncio
import hashlib
import json
import sqlite3
from dataclasses import dataclass, field
from pathlib import Path

import httpx
from starlette.applications import Starlette
from starlette.responses import JSONResponse
from starlette.routing import Route

PAGE = 20
FAULTS = {
    "earth": {"empty_page": "Page 4 comes back empty", "changes": "Source changes while it is read"},
    "planetary": {"cut_off": "Part 2 was cut off during upload"},
    "innovation": {"dropped": "Connection drops after 20 rows"},
}


@dataclass
class Read:
    rows: list = field(default_factory=list)
    declared: int | None = None
    withdrawn: dict = field(default_factory=dict)
    log: list = field(default_factory=list)
    problem: str = ""
    resume: dict | None = None


# --- 1. a paged REST API ---

def paged_api(rows, fault=None) -> Starlette:
    """The source system. Page 2 is rate limited once, as such APIs are."""
    state = {"revision": hashlib.sha256(json.dumps(rows).encode()).hexdigest()[:8], "limited": False}

    async def records(request):
        page = int(request.query_params.get("page", 1))
        if page == 2 and not state["limited"]:
            state["limited"] = True
            return JSONResponse({"error": "too many requests"}, 429, {"Retry-After": "0.05"})
        if page == 3 and fault == "changes" and not state["revision"].endswith("+1"):
            state["revision"] += "+1"
        batch = [] if page == 4 and fault == "empty_page" else rows[(page - 1) * PAGE:page * PAGE]
        return JSONResponse({"records": batch}, headers={
            "Total-Records": str(len(rows)), "Catalog-Revision": state["revision"]})

    return Starlette(routes=[Route("/records", records)])


async def _read_api(app, resume) -> Read:
    out = Read()
    page, revision = 1, None
    if resume:
        page, revision, out.rows = resume["page"], resume["revision"], list(resume["rows"])
        out.log.append(f"Going on from page {page}; {len(out.rows)} records kept from the last read")
    restarts = 0
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://source") as client:
        while True:
            for _ in range(4):
                reply = await client.get("/records", params={"page": page})
                if reply.status_code != 429:
                    break
                wait = min(float(reply.headers.get("Retry-After", 1)), 2)
                out.log.append(f"Page {page}: 429, waited {wait:g} s and asked again")
                await asyncio.sleep(wait)
            if reply.status_code != 200:
                out.problem = f"page {page} answered {reply.status_code}"
                break
            now = reply.headers["Catalog-Revision"]
            if revision and now != revision:
                if restarts == 2:
                    out.problem = "the source kept changing while it was read"
                    break
                restarts += 1
                out.log.append(f"Page {page}: the source changed since page 1. Started again from page 1")
                page, revision, out.rows = 1, None, []
                continue
            revision, out.declared = now, int(reply.headers["Total-Records"])
            batch = reply.json()["records"]
            out.log.append(f"Page {page}: 200, {len(batch)} records")
            if not batch:
                break
            out.rows += batch
            page += 1
            if len(out.rows) >= out.declared:
                break
    if not out.problem and out.declared is not None and len(out.rows) < out.declared:
        out.problem = f"page {page} answered 200 with an empty list, though the source says it holds {out.declared}"
    if out.problem and out.rows:
        out.resume = {"page": page, "revision": revision, "rows": out.rows}
    return out


def read_api(app, resume=None) -> Read:
    return asyncio.run(_read_api(app, resume))


# --- 2. files dropped under a bucket prefix, with a manifest ---

def write_drop(folder: Path, rows, size=PAGE):
    folder.mkdir(parents=True)
    parts = []
    for n in range(0, len(rows), size):
        name, data = f"part-{n // size + 1:04}.jsonl", "".join(json.dumps(r) + "\n" for r in rows[n:n + size]).encode()
        (folder / name).write_bytes(data)
        parts.append({"key": name, "records": len(rows[n:n + size]), "sha256": hashlib.sha256(data).hexdigest()})
    (folder / "manifest.json").write_text(json.dumps({"records": len(rows), "parts": parts}, indent=1))


def read_drop(folder: Path, fault=None) -> Read:
    out = Read()
    manifest = json.loads((folder / "manifest.json").read_text())
    out.declared, bad = manifest["records"], []
    out.log.append(f"manifest.json: {len(manifest['parts'])} parts, {out.declared} records")
    for n, part in enumerate(manifest["parts"], 1):
        path = folder / part["key"]
        data = path.read_bytes() if path.exists() else b""
        if fault == "cut_off" and n == 2:
            data = data[:len(data) // 2]
        if hashlib.sha256(data).hexdigest() != part["sha256"]:
            bad.append(part["key"])
            out.log.append(f"{part['key']}: {len(data)} bytes, checksum does not match the manifest. Not used")
            continue
        out.rows += [json.loads(line) for line in data.splitlines()]
        out.log.append(f"{part['key']}: checksum matches, {part['records']} records")
    if bad:
        out.problem = f"{', '.join(bad)} does not match the checksum in the manifest"
    return out


# --- 3. another team's relational database ---

SOURCE_DDL = """
CREATE TABLE contact (id INTEGER PRIMARY KEY, name TEXT NOT NULL, email TEXT NOT NULL UNIQUE);
CREATE TABLE project_data (
  code TEXT PRIMARY KEY, title TEXT NOT NULL, summary TEXT NOT NULL, office TEXT NOT NULL,
  contact_id INTEGER NOT NULL REFERENCES contact(id), release_level TEXT NOT NULL, rights TEXT,
  changed_on TEXT NOT NULL, period TEXT, area TEXT, doi TEXT, license TEXT, withdrawn_reason TEXT);
CREATE TABLE project_tag (code TEXT NOT NULL REFERENCES project_data(code), position INTEGER NOT NULL,
  tag TEXT NOT NULL, PRIMARY KEY (code, position));
CREATE TABLE project_file (code TEXT NOT NULL REFERENCES project_data(code), url TEXT NOT NULL, media_type TEXT,
  PRIMARY KEY (code, url));
"""


def write_database(path: Path, rows, withdrawn):
    with sqlite3.connect(path) as db:
        db.executescript(SOURCE_DDL)
        for r in rows:
            who = r["contactPoint"]
            email = who["hasEmail"].removeprefix("mailto:")
            db.execute("INSERT OR IGNORE INTO contact (name, email) VALUES (?, ?)", (who["fn"], email))
            contact = db.execute("SELECT id FROM contact WHERE email = ?", (email,)).fetchone()[0]
            db.execute("INSERT INTO project_data VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)", (
                r["identifier"], r["title"], r["description"], r["publisher"]["name"], contact, r["accessLevel"],
                r.get("rights"), r["modified"], r["temporal"], r["spatial"],
                r.get("landingPage", "").removeprefix("https://doi.org/") or None, r["license"],
                withdrawn.get(r["identifier"])))
            db.executemany("INSERT INTO project_tag VALUES (?,?,?)",
                           [(r["identifier"], n, t) for n, t in enumerate(r["keyword"])])
            db.executemany("INSERT INTO project_file VALUES (?,?,?)",
                           [(r["identifier"], d["downloadURL"], d.get("mediaType")) for d in r["distribution"]])
    db.close()


def read_database(path: Path, fault=None) -> Read:
    out = Read()
    db = sqlite3.connect(f"file:{path}?mode=ro", uri=True, isolation_level=None)
    db.row_factory = sqlite3.Row
    try:
        db.execute("BEGIN")  # one snapshot, so the count and the rows describe the same moment
        out.declared = db.execute("SELECT count(*) FROM project_data").fetchone()[0]
        out.log.append(f"Opened one read-only snapshot: {out.declared} rows, withdrawn ones included")
        cursor = db.execute("""
            SELECT p.*, c.name AS contact_name, c.email,
              (SELECT json_group_array(tag) FROM (SELECT tag FROM project_tag t WHERE t.code = p.code
                 ORDER BY position)) AS tags,
              (SELECT json_group_array(json_object('downloadURL', url, 'mediaType', media_type))
                 FROM project_file f WHERE f.code = p.code) AS files
            FROM project_data p JOIN contact c ON c.id = p.contact_id ORDER BY p.code""")
        for n, r in enumerate(cursor):
            if fault == "dropped" and n == 20:
                raise sqlite3.OperationalError("connection dropped")
            if r["withdrawn_reason"]:
                out.withdrawn[r["code"]] = r["withdrawn_reason"]
                continue
            body = {
                "identifier": r["code"], "title": r["title"], "description": r["summary"],
                "keyword": json.loads(r["tags"]), "modified": r["changed_on"], "publisher": {"name": r["office"]},
                "contactPoint": {"fn": r["contact_name"], "hasEmail": f"mailto:{r['email']}"},
                "accessLevel": r["release_level"], "bureauCode": ["900:00"], "programCode": ["900:001"],
                "license": r["license"], "temporal": r["period"], "spatial": r["area"],
                "distribution": [{k: v for k, v in f.items() if v} for f in json.loads(r["files"])],
                "landingPage": f"https://doi.org/{r['doi']}" if r["doi"] else None, "rights": r["rights"],
            }
            out.rows.append({k: v for k, v in body.items() if v is not None})
        out.log.append(f"Read {len(out.rows)} rows and {len(out.withdrawn)} marked as withdrawn")
    except sqlite3.OperationalError as error:
        got = len(out.rows) + len(out.withdrawn)
        out.problem = f"the {error} after {got} of {out.declared} rows"
        out.log.append(f"Row {got + 1}: {error}")
    finally:
        db.close()
    return out
