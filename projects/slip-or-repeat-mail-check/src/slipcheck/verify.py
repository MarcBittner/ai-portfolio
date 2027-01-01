"""Check a downloaded record: python verify.py (standard library only)."""

import hashlib
import json
import sys
from pathlib import Path


def fingerprint(data):
    return hashlib.sha256(data).hexdigest()


def line_fingerprint(line):
    body = {k: v for k, v in line.items() if k != "hash"}
    return fingerprint(json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode())


def check(folder):
    doc = json.loads((folder / "record.json").read_text(encoding="utf-8"))
    problems = []
    listed = {o["item"]: o["sha256"] for o in doc["originals"]}
    found = {p.name for p in (folder / "originals").iterdir()}
    problems += [f"not listed: {name}" for name in sorted(found - set(listed))]
    for item, sha in listed.items():
        path = folder / "originals" / item
        if not path.is_file():
            problems.append(f"missing: {item}")
        elif fingerprint(path.read_bytes()) != sha:
            problems.append(f"changed: {item}")
    previous = "0" * 64
    collected = {}
    for number, line in enumerate(doc["entries"], 1):
        if line["seq"] != number or line["prev"] != previous or line_fingerprint(line) != line["hash"]:
            problems.append(f"list broken at line {number}")
            break
        previous = line["hash"]
        if line["did"] == "collected":
            collected[line["item"]] = line["item_sha256"]
    if doc["last_fingerprint"] != previous:
        problems.append("the last fingerprint does not match the list")
    if collected != listed:
        problems.append("the originals do not match the lines that collected them")
    return problems


if __name__ == "__main__":
    problems = check(Path(__file__).resolve().parent)
    print("\n".join(problems) if problems else "OK: originals and list match their fingerprints.")
    sys.exit(1 if problems else 0)
