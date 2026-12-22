"""Read an export through its adapter file into train and test rows. Nothing else reads the raw file."""
import hashlib
import json
import re
import subprocess
from collections import Counter
from pathlib import Path

import duckdb
import yaml

from . import cut


def load(path: str | Path) -> dict:
    cfg = yaml.safe_load(Path(path).read_text())
    for key in ("name", "slug", "columns", "approve_when", "split", "target"):
        if key not in cfg:
            raise ValueError(f"adapter {path}: missing '{key}'")
    return cfg


def fetch(cfg: dict, data_dir: Path) -> list[Path]:
    """Download the files the adapter names and refuse any whose checksum differs."""
    data_dir.mkdir(parents=True, exist_ok=True)
    out = []
    for f in cfg.get("files", []):
        dest = data_dir / f["name"]
        if not dest.exists():
            # curl, because the California data portal refuses Python's HTTP client.
            part = dest.with_suffix(".part")
            subprocess.run(["curl", "-sSfL", "--retry", "3", "--max-time", "900", "-o", str(part), f["url"]], check=True)
            part.rename(dest)
        got = hashlib.sha256(dest.read_bytes()).hexdigest()
        if got != f["sha256"]:
            raise ValueError(f"{dest.name}: checksum {got[:12]} does not match the adapter ({f['sha256'][:12]}). The publisher changed the file.")
        out.append(dest)
    return out


def read_rows(files: list[Path], cfg: dict) -> list[dict]:
    con = duckdb.connect()
    lit = ",".join("'" + str(f).replace("'", "''") + "'" for f in files)
    if files[0].suffix == ".parquet":
        src = f"read_parquet([{lit}])"
    else:
        src = f"read_csv_auto([{lit}], header=true, all_varchar=true)"
    where = ""
    params = []
    if w := cfg.get("where"):
        where = f' where contains("{w["column"]}", ?)'
        params = [w["contains"]]
    cur = con.execute(f"select * from {src}{where}", params)
    names = [d[0] for d in cur.description]
    return [dict(zip(names, r, strict=True)) for r in cur.fetchall()]


def case_type_of(row: dict, cols: dict) -> str:
    if spec := cols.get("case_type_from_text"):
        m = re.search(spec["pattern"], row[cols["rationale"]] or "")
        if not m:
            return ""
        for label, rx in spec["groups"].items():
            if re.search(rx, m.group(1), re.I):
                return label
        return ""
    keys = cols["case_type"] if isinstance(cols["case_type"], list) else [cols["case_type"]]
    parts = [str(row.get(k) or "").strip() for k in keys]
    return " / ".join(parts) if all(parts) else ""


def approved(value: str, rule: dict) -> bool:
    if "equals" in rule:
        return value == rule["equals"]
    return value.startswith(rule["starts_with"])


def canonical(rows: list[dict], cfg: dict) -> tuple[list[dict], list[dict], dict]:
    """Return (train, test, ingest report)."""
    cols, split, rej, seen = cfg["columns"], cfg["split"], Counter(), set()
    train, test = [], []
    for row in rows:
        text = row.get(cols["rationale"]) or ""
        decision = str(row.get(cols["decision"]) or "")
        cid = hashlib.sha1(text.encode()).hexdigest()[:12] if cols["case_id"] == "hash" else str(row.get(cols["case_id"]) or "")
        if not (cid and text and decision):
            rej["missing id, decision or reason"] += 1
            continue
        if cid in seen:
            rej["duplicate id"] += 1
            continue
        seen.add(cid)
        if "test_hash_share" in split:
            h = int(hashlib.sha1(cid.encode()).hexdigest()[:8], 16) / 0xFFFFFFFF
            part, year = (test if h < split["test_hash_share"] else train), None
        else:
            try:
                year = int(row[cols["year"]])
            except (KeyError, TypeError, ValueError):
                rej["unreadable year"] += 1
                continue
            if year in split["test_years"]:
                part = test
            elif year in split["train_years"]:
                part = train
            else:
                rej["outside the years used"] += 1
                continue
        ctype = case_type_of(row, cols)
        if not ctype:
            rej["no case type"] += 1
            continue
        facts = cut.facts(text) if cfg.get("facts", {}).get("cut") == "verdict_sentences" else text
        part.append({
            "id": cid, "type": ctype, "year": year, "approve": approved(decision, cfg["approve_when"]),
            "facts": facts, "has_facts": len(facts) >= cfg.get("facts", {}).get("min_chars", 200),
            "rationale": text, "attrs": {a: str(row.get(a) or "") for a in cols.get("attributes", [])},
        })
    report = {"rows_read": len(rows), "train": len(train), "test": len(test), "rejected": dict(rej),
              "train_no_facts": sum(not c["has_facts"] for c in train), "test_no_facts": sum(not c["has_facts"] for c in test)}
    return train, test, report


def write(path: Path, cases: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w") as f:
        for c in cases:
            f.write(json.dumps(c, separators=(",", ":")) + "\n")


def read(path: Path) -> list[dict]:
    with path.open() as f:
        return [json.loads(line) for line in f]


def ingest(adapter_path: str | Path, data_dir: Path, out_dir: Path) -> dict:
    cfg = load(adapter_path)
    train, test, report = canonical(read_rows(fetch(cfg, data_dir), cfg), cfg)
    write(out_dir / "train.jsonl", train)
    write(out_dir / "test.jsonl", test)
    (out_dir / "ingest.json").write_text(json.dumps(report, indent=1))
    return report
