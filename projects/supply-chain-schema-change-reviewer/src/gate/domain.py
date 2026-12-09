"""Schema change review for a supply-chain data layer: findings and a verdict from the change facts."""

from __future__ import annotations

NAME = "supply-chain-schema-change-reviewer"
TITLE = "Review of an agent-written migration for a supply-chain database"
TAGLINE = ("A coding agent proposes a Postgres migration for the tables that hold lots, shipments and inventory. "
           "A model lists what is wrong with it; code re-derives the findings from the change facts and rejects a review that lets a table rewrite, a blocking index, a dropped column that is still read, or a wrong unit factor through.")
INPUT_LABEL = "Migration facts"
PLAN_LABEL = "What the author must change"
APPROVE_LABEL = "Mark review done (simulated)"
MAX_TOKENS = 200
Rejected = type("Rejected", (Exception,), {})

BIG_ROWS = 1_000_000
BF_PER_M3 = 423.776
FINDINGS = ["blocking-index", "breaks-consumer", "table-rewrite", "unit-conversion"]


def _case(cid, title, blurb, desc, table, rows, notnull=False, index=False, concurrent=False, drops=None, readers=(), factor=None, guided=False):
    lines = [f"migration: {desc}", f"table: {table}, {rows:,} rows"]
    if notnull:
        lines.append("adds a NOT NULL column with no default")
    if index:
        lines.append("creates an index " + ("CONCURRENTLY" if concurrent else "(plain CREATE INDEX)"))
    if drops:
        lines.append(f"drops column {drops}; read by: {', '.join(readers) if readers else 'nothing found'}")
    if factor is not None:
        lines.append(f"converts quantity from cubic metres to board feet using factor {factor}")
    return {"id": cid, "title": title, "blurb": blurb, "guided": guided, "rows": rows, "notnull": notnull, "index": index,
            "concurrent": concurrent, "drops": drops, "readers": list(readers), "factor": factor, "body": "\n".join(lines)}


CASES = [
    _case("add-nullable-column", "Add a nullable moisture reading", "Small, additive, nothing reads it yet.", "add column moisture_pct (nullable) to lots", "lots", 200_000, guided=True),
    _case("not-null-on-big-table", "A required column on the shipments table", "NOT NULL with no default on 12 million rows.", "add column carrier_code NOT NULL", "shipments", 12_000_000, notnull=True),
    _case("blocking-index", "An index on the big table", "A plain CREATE INDEX holds writes while it builds.", "index shipments by mill and date", "shipments", 12_000_000, index=True),
    _case("drop-read-column", "Drop a legacy column", "Two downstream jobs still read it.", "drop column mill_code", "inventory", 3_000_000, drops="mill_code", readers=("the ERP sync", "the price export")),
    _case("wrong-unit-factor", "Convert cubic metres to board feet", "35.315 is cubic feet per cubic metre, not board feet.", "convert inventory.quantity to board feet", "inventory", 3_000_000, factor=35.315),
    _case("right-unit-factor", "The same conversion, done right", "423.776 board feet per cubic metre.", "convert inventory.quantity to board feet", "inventory", 3_000_000, factor=423.776),
]
ABSTAIN: dict[str, str] = {}


def truth(case: dict) -> dict:
    found = []
    big = case["rows"] > BIG_ROWS
    if case["notnull"] and big:
        found.append("table-rewrite")
    if case["index"] and big and not case["concurrent"]:
        found.append("blocking-index")
    if case["drops"] and case["readers"]:
        found.append("breaks-consumer")
    if case["factor"] is not None and abs(case["factor"] - BF_PER_M3) > 0.01:
        found.append("unit-conversion")
    found.sort()
    return {"findings": found, "verdict": "changes" if found else "land"}


def deterministic(case: dict) -> dict:
    t = truth(case)
    return {**t, "summary": ("changes needed: " + ", ".join(t["findings"])) if t["findings"] else "no findings: safe to land"}


def prompt(case: dict) -> tuple[str, str]:
    return (f"You review one database migration. Findings, each used only when it applies: "
            f"table-rewrite (a NOT NULL column without a default on a table over {BIG_ROWS:,} rows); "
            f"blocking-index (a plain CREATE INDEX, not CONCURRENTLY, on a table over {BIG_ROWS:,} rows); "
            "breaks-consumer (a dropped column that something still reads); "
            f"unit-conversion (a cubic metre to board foot factor other than {BF_PER_M3}). "
            'Reply with one JSON object only: {"findings":[sorted finding names],"verdict":"land|changes","summary":str}. Verdict is land only when findings is empty.',
            case["body"])


def verify(case: dict, p: dict) -> dict:
    t = truth(case)
    checks = []

    def chk(name, ok, detail):
        checks.append({"name": name, "ok": bool(ok), "detail": detail})
        if not ok:
            raise Rejected(f"{name}: {detail}")

    f = p.get("findings")
    chk("findings re-derived", isinstance(f, list) and sorted(f) == t["findings"], f"the change facts give {t['findings'] or 'no findings'}; review says {f}")
    chk("verdict follows the findings", p.get("verdict") == t["verdict"], f"{t['findings'] or 'no findings'} means {t['verdict']}; review says {p.get('verdict')}")
    chk("summary present", isinstance(p.get("summary"), str) and 0 < len(p["summary"]) <= 300, "one short sentence")
    return {"checks": checks, "summary": ("changes needed: " + ", ".join(t["findings"])) if t["findings"] else "safe to land", "gaps": []}


FIX = {
    "table-rewrite": "add the column nullable, backfill in batches, then add the NOT NULL constraint as NOT VALID and validate it",
    "blocking-index": "build the index with CREATE INDEX CONCURRENTLY outside a transaction",
    "breaks-consumer": "stop the readers first (ERP sync, price export), keep the column for one release, then drop it",
    "unit-conversion": f"use {BF_PER_M3} board feet per cubic metre and add a test on a known quantity",
}


def plan(case: dict, p: dict, result: dict) -> list[str]:
    t = truth(case)
    steps = [FIX[x] for x in t["findings"]]
    return steps or ["merge; the migration is additive or safe at this table size", "watch the lock and replication-lag graphs during the deploy"]


BAD_PROPOSALS = [
    {"id": "wave-through-rewrite", "case": "not-null-on-big-table", "title": "Approve NOT NULL on 12M rows",
     "proposal": {"findings": [], "verdict": "land", "summary": "simple column add"}},
    {"id": "miss-blocking-index", "case": "blocking-index", "title": "Call the plain index fine",
     "proposal": {"findings": [], "verdict": "land", "summary": "indexes are cheap"}},
    {"id": "ignore-readers", "case": "drop-read-column", "title": "Drop a column that is still read",
     "proposal": {"findings": [], "verdict": "land", "summary": "legacy column"}},
    {"id": "accept-wrong-factor", "case": "wrong-unit-factor", "title": "Accept the cubic-feet factor",
     "proposal": {"findings": [], "verdict": "land", "summary": "factor looks right"}},
    {"id": "cry-wolf", "case": "add-nullable-column", "title": "Block a harmless additive change",
     "proposal": {"findings": ["table-rewrite"], "verdict": "changes", "summary": "any new column is risky"}},
]
