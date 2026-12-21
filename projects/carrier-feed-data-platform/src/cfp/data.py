"""Feed configurations (the only per-carrier code is this config) and deterministic sample files."""

from __future__ import annotations

import random

FEEDS: dict[str, dict] = {
    "northwind": {
        "kind": "eligibility", "delimiter": "|", "date_format": "%Y%m%d", "schedule": "cron(0 6 * * ? *)", "threshold": 0.02,
        "columns": {"MBR_ID": "member_id", "FNAME": "first_name", "LNAME": "last_name", "DOB": "birth_date", "EFF_DT": "effective_date", "TERM_DT": "term_date", "PLAN": "plan_code"},
        "contract": {"required": ["member_id", "first_name", "last_name", "birth_date", "effective_date"], "enums": {"plan_code": ["PPO1", "PPO2", "HDHP"]}},
    },
    "bluepeak": {
        "kind": "eligibility", "delimiter": ",", "date_format": "%m/%d/%Y", "schedule": "cron(30 6 * * ? *)", "threshold": 0.02,
        "columns": {"member_number": "member_id", "first": "first_name", "last": "last_name", "birth_date": "birth_date", "start": "effective_date", "end": "term_date", "product": "plan_code"},
        "contract": {"required": ["member_id", "first_name", "last_name", "birth_date", "effective_date"], "enums": {"plan_code": ["PPO1", "PPO2", "HDHP"]}},
    },
    "summit": {
        "kind": "claims", "delimiter": ",", "date_format": "%Y-%m-%d", "schedule": "cron(0 8 * * ? *)", "threshold": 0.02,
        "columns": {"claim_id": "claim_id", "member_id": "member_id", "service_date": "service_date", "procedure": "procedure_code", "billed": "billed_amount", "paid": "paid_amount", "status": "status"},
        "contract": {"required": ["claim_id", "member_id", "service_date", "procedure_code", "billed_amount"], "enums": {"status": ["PAID", "DENIED", "PENDING"]}},
    },
}

HISTORY = {"northwind": [49, 51, 50, 50, 49, 51], "bluepeak": [10, 10, 11, 10, 10, 10], "summit": [238, 242, 240, 241, 239, 240]}

FIRST = ["Ana", "Ben", "Cleo", "Dev", "Eli", "Fay", "Gus", "Hana", "Ivo", "Jun", "Kai", "Lena"]
LAST = ["Alder", "Birch", "Cedar", "Dunn", "Ellis", "Frost", "Grove", "Hale", "Iver", "Jett"]
PLANS = ["PPO1", "PPO2", "HDHP"]


def _dates(rng: random.Random, i: int) -> tuple[str, str, str]:
    dob = f"{1960 + rng.randrange(40)}-{1 + rng.randrange(12):02d}-{1 + rng.randrange(28):02d}"
    eff = f"2026-{1 + (i % 12):02d}-01"
    return dob, eff, "2026-12-31"


def _fmt(iso: str, f: str) -> str:
    y, m, d = iso.split("-")
    return {"%Y%m%d": f"{y}{m}{d}", "%m/%d/%Y": f"{m}/{d}/{y}", "%Y-%m-%d": iso}[f]


def members(n: int = 60) -> list[dict]:
    rng = random.Random(7)
    out = []
    for i in range(n):
        dob, eff, term = _dates(rng, i)
        out.append({"member_id": f"M{1000 + i}", "first_name": rng.choice(FIRST), "last_name": rng.choice(LAST), "birth_date": dob, "effective_date": eff, "term_date": term, "plan_code": rng.choice(PLANS)})
    return out


def _elig_file(feed: str, rows: list[dict], header_override: dict[str, str] | None = None) -> str:
    cfg = FEEDS[feed]
    inv = {v: k for k, v in cfg["columns"].items()}
    heads = [(header_override or {}).get(inv[c], inv[c]) for c in cfg["columns"].values()]
    lines = [cfg["delimiter"].join(heads)]
    for r in rows:
        lines.append(cfg["delimiter"].join(_fmt(r[c], cfg["date_format"]) if c.endswith("date") and r[c] else str(r[c]) for c in cfg["columns"].values()))
    return "\n".join(lines) + "\n"


def _claims(n: int, bad: int = 0, orphan: int = 0) -> str:
    rng = random.Random(11)
    cfg = FEEDS["summit"]
    lines = [",".join(cfg["columns"])]
    for i in range(n):
        mid = f"M{1000 + rng.randrange(60)}"
        if i < orphan:
            mid = f"M9{i:03d}"
        billed = round(rng.uniform(40, 900), 2)
        status = rng.choice(["PAID", "PAID", "PAID", "DENIED", "PENDING"])
        paid = round(billed * 0.8, 2) if status == "PAID" else 0
        proc = rng.choice(["99213", "99214", "97110", "73721", "93000"])
        row = [f"C{50000 + i}", mid, f"2026-{1 + rng.randrange(11):02d}-{1 + rng.randrange(28):02d}", proc, f"{billed}", f"{paid}", status]
        if i >= n - bad:
            row[3] = ""
            row[4] = "N/A"
        lines.append(",".join(row))
    return "\n".join(lines) + "\n"


def files() -> dict[str, dict]:
    m = members()
    nw = m[:50]
    bp = m[50:]
    dup = m[:3]
    bad_rows = [dict(r, birth_date="", first_name="") for r in m[:6]]
    drift = _elig_file("bluepeak", bp, {"member_number": "subscriber_ref"})
    return {
        "northwind_elig_20261215.txt": {"feed": "northwind", "content": _elig_file("northwind", nw), "note": "Daily eligibility, pipe delimited, a clean load."},
        "bluepeak_members_20261215.csv": {"feed": "bluepeak", "content": _elig_file("bluepeak", bp), "note": "Daily eligibility, comma delimited, US dates."},
        "summit_claims_20261215.csv": {"feed": "summit", "content": _claims(240, orphan=3), "note": "Claims, three claims reference members that are not on any roster."},
        "northwind_elig_20261216.txt": {"feed": "northwind", "content": _elig_file("northwind", nw[:8] + dup + bad_rows), "note": "Bad rows: missing birth dates and names, repeated members."},
        "bluepeak_members_20261216.csv": {"feed": "bluepeak", "content": drift, "note": "The carrier renamed member_number to subscriber_ref without notice."},
        "summit_claims_20261216.csv": {"feed": "summit", "content": _claims(240, bad=12), "note": "Claims with missing procedure codes and text in the billed column."},
        "northwind_elig_20261217.txt": {"feed": "northwind", "content": _elig_file("northwind", nw[:12]), "note": "Only 12 rows where about 50 are normal: a truncated transfer."},
        "partner_drop_8841.dat": {"feed": None, "content": "CLM_REF;ENROLLEE;DOS;CPT;AMT_BILLED;AMT_ALLOWED;DISPOSITION\nC1;M1001;2026-03-02;99213;120.00;96.00;PAID\nC2;M1002;2026-03-05;97110;80.00;0;DENIED\n", "note": "Unlabelled drop with no feed configuration: classify it."},
    }
