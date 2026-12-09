"""Ingest events into SQL, find attack paths, score exposures. The verdict is decided here, never by a model."""

import re
import sqlite3

from exposuredesk import data

SCHEMA = """
CREATE TABLE asset(id TEXT PRIMARY KEY, name TEXT, service TEXT, exposure TEXT, criticality INTEGER, owner TEXT);
CREATE TABLE edge(src TEXT REFERENCES asset(id), dst TEXT REFERENCES asset(id), how TEXT, PRIMARY KEY(src, dst));
CREATE TABLE finding(id TEXT PRIMARY KEY, asset TEXT REFERENCES asset(id), title TEXT, cvss REAL, epss REAL, kev INTEGER, patch INTEGER);
CREATE TABLE proof(finding TEXT PRIMARY KEY REFERENCES finding(id), outcome TEXT, evidence TEXT);
CREATE TABLE ingest(seq INTEGER PRIMARY KEY AUTOINCREMENT, source TEXT, key TEXT, result TEXT);
"""
LABEL = {"fix_now": "Fix now", "schedule": "Schedule", "accept": "Can wait"}


def events() -> list[tuple]:
    """The three feeds interleaved as they would arrive: out of order and with redeliveries."""
    ev = [("scanner", r[0], r) for r in data.SCAN]
    ev += [("proof", k, (k, *v)) for k, v in data.PROOF.items()]
    ev += [("inventory", r[0], r) for r in data.ASSETS]
    ev += ev[:3]
    return ev


def ingest(db: sqlite3.Connection, evs: list[tuple]) -> dict:
    """Idempotent upsert by key, so redelivery and ordering cannot change the result."""
    sql = {"scanner": "INSERT OR IGNORE INTO finding VALUES(?,?,?,?,?,?,?)",
           "proof": "INSERT OR IGNORE INTO proof VALUES(?,?,?)",
           "inventory": "INSERT OR IGNORE INTO asset VALUES(?,?,?,?,?,?)"}
    out = {"received": 0, "applied": 0, "duplicates": 0}
    for source, key, row in evs:
        applied = db.execute(sql[source], row).rowcount == 1
        db.execute("INSERT INTO ingest(source,key,result) VALUES(?,?,?)", (source, key, "applied" if applied else "duplicate"))
        out["received"] += 1
        out["applied" if applied else "duplicates"] += 1
    return out


def build() -> tuple[sqlite3.Connection, dict]:
    db = sqlite3.connect(":memory:", check_same_thread=False)
    db.row_factory = sqlite3.Row
    db.executescript(SCHEMA)
    stats = ingest(db, events())
    db.executemany("INSERT INTO edge VALUES(?,?,?)", data.EDGES)
    return db, stats


# An attacker moves from internet-facing assets; a hop counts only along declared edges.
PATH_SQL = """
WITH RECURSIVE walk(at, path, depth) AS (
  SELECT ?, ?, 0
  UNION ALL
  SELECT e.dst, walk.path || '>' || e.dst, walk.depth + 1 FROM walk JOIN edge e ON e.src = walk.at
  WHERE walk.depth < 5 AND instr(walk.path, e.dst) = 0)
SELECT w.path, w.depth FROM walk w JOIN asset a ON a.id = w.at
WHERE a.criticality = 3 ORDER BY w.depth, w.path LIMIT 1
"""


def crown_path(db: sqlite3.Connection, asset: str) -> list[str]:
    row = db.execute(PATH_SQL, (asset, asset)).fetchone()
    return row["path"].split(">") if row else []


def reachable(db: sqlite3.Connection) -> set[str]:
    rows = db.execute("""WITH RECURSIVE r(id) AS (SELECT id FROM asset WHERE exposure='internet'
                         UNION SELECT e.dst FROM edge e JOIN r ON e.src = r.id) SELECT id FROM r""")
    return {r["id"] for r in rows}


def score(f: dict) -> dict:
    parts = {
        "severity": round(f["cvss"] * 2),
        "likelihood": round(f["epss"] * 15) + (10 if f["kev"] else 0),
        "proof": {"proven": 30, "blocked": -20, None: 0}[f["outcome"]],
        "reach": (10 if f["reachable"] else 0) - (15 if f["exposure"] == "isolated" else 0),
        "business": f["criticality"] * 5 + (10 if f["path"] else 0),
    }
    total = max(0, min(100, sum(parts.values())))
    if f["outcome"] == "proven" and (f["path"] or f["criticality"] == 3):
        verdict, rule = "fix_now", "proven exploitable with a route to a critical system"
    elif total >= 70:
        verdict, rule = "fix_now", "score of 70 or more"
    elif total >= 35:
        verdict, rule = "schedule", "score from 35 to 69"
    else:
        verdict, rule = "accept", "score under 35"
    return {"score": total, "parts": parts, "verdict": verdict, "rule": rule}


def exposures(db: sqlite3.Connection) -> list[dict]:
    reach = reachable(db)
    rows = db.execute("""SELECT f.*, a.name asset_name, a.service, a.exposure, a.criticality, a.owner, p.outcome, p.evidence
                         FROM finding f JOIN asset a ON a.id = f.asset LEFT JOIN proof p ON p.finding = f.id""").fetchall()
    names = {r["id"]: r["name"] for r in db.execute("SELECT id, name FROM asset")}
    out = []
    for r in rows:
        f = dict(r)
        f["reachable"] = f["asset"] in reach
        f["path"] = crown_path(db, f["asset"])
        f["path_names"] = [names[a] for a in f["path"]]
        f.update(score(f))
        f["note"] = data.NOTES.get(f["id"])
        out.append(f)
    out.sort(key=lambda f: (f["verdict"] != "fix_now", -f["score"], f["id"]))
    return out


def evaluate(items: list[dict]) -> dict:
    """Per-class recall against the hand labels, beside a severity-only baseline (CVSS 9+ now, 7+ scheduled)."""
    def baseline(f):
        return "fix_now" if f["cvss"] >= 9 else "schedule" if f["cvss"] >= 7 else "accept"

    rows = []
    for cls in LABEL:
        members = [f for f in items if data.LABELS[f["id"]] == cls]
        rows.append({"class": LABEL[cls], "cases": len(members),
                     "desk": sum(f["verdict"] == cls for f in members),
                     "severity_only": sum(baseline(f) == cls for f in members)})
    missed = [f["id"] for f in items if data.LABELS[f["id"]] == "fix_now" and f["verdict"] != "fix_now"]
    gate = not missed and all(r["desk"] / r["cases"] >= 0.8 for r in rows)
    return {"rows": rows, "missed_fix_now": missed, "gate": "pass" if gate else "fail",
            "severity_only_fix_now": sorted(f["id"] for f in items if baseline(f) == "fix_now")}


def evidence(f: dict) -> str:
    path = " -> ".join(f["path_names"]) or "no route to a critical system"
    return (f"Finding {f['id']}: {f['title']} on {f['asset_name']} ({f['service']}), owner {f['owner']}. "
            f"Severity {f['cvss']}. Exploit test: {f['outcome'] or 'not tested'}. {f['evidence'] or ''} "
            f"Attack path: {path}. Decision: {LABEL[f['verdict']]}, score {f['score']} of 100, because {f['rule']}.")


def prompt_facts(f: dict) -> str:
    """What the model sees: no score or severity, which small models restate as claims of their own."""
    path = " then ".join(f["path_names"][1:])
    reach = f"From there an attacker can reach {path}." if path else "No route onward to another critical system is known."
    tested = f"We tested it: {f['evidence']}" if f["evidence"] else "It has not been exploit-tested."
    return (f"The weakness is still open: {f['title']} on {f['asset_name']}, used for {f['service']}. {tested} {reach} "
            f"Our decision: {LABEL[f['verdict']]}.")


FALSE_STATE = r"\b(?:mitigated|resolved|remediated|patched|has been fixed|is fixed|not applicable|improve\w* the (?:security )?score)\b"


def template_memo(f: dict) -> str:
    action = {"fix_now": f"{f['owner']} should fix this now.", "schedule": f"{f['owner']} should schedule this fix.",
              "accept": "This can wait; record the acceptance and review it next quarter."}[f["verdict"]]
    return f"{evidence(f)} {action}"


NUM = re.compile(r"\d+(?:\.\d+)?")
IDS = re.compile(r"\b(?:CVE-\d{4}-\d+|[FA]\d{2})\b")
CONTRADICT = {"fix_now": r"can (?:safely )?wait|no action|ignore|accept(?:ed)? the risk|low risk",
              "accept": r"risky|immediately|fix (?:this )?now|urgent|emergency",
              "schedule": r"no action|ignore|immediately|emergency"}


def check_draft(text: str, f: dict) -> str | None:
    """Why a model draft may not be shown, or None. Numbers and ids must come from the evidence."""
    src = evidence(f)
    if not text.strip():
        return "empty draft"
    extra = [i for i in IDS.findall(text) if i not in src]
    if extra:
        return f"cites {extra[0]}, which is not in the evidence"
    bad = [n for n in NUM.findall(IDS.sub("", text)) if n not in set(NUM.findall(src))]
    if bad:
        return f"states the figure {bad[0]}, which is not in the evidence"
    m = re.search(FALSE_STATE, text, re.I)
    if m:
        return f"claims '{m.group(0)}', which the evidence does not show"
    m = re.search(CONTRADICT[f["verdict"]], text, re.I)
    if m:
        return f"says '{m.group(0)}', which contradicts the decision '{LABEL[f['verdict']]}'"
    return None
