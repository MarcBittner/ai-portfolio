"""Raw filing text to citable passages: parse, reject, de-duplicate, apply repeals."""
import hashlib
import re
from dataclasses import dataclass
from pathlib import Path

DATA = Path(__file__).parent / "data"
REQUIRED = ("TYPE", "JURISDICTION", "CITATION", "TITLE", "DATE")
PIN = re.compile(r"^(s\.\d+|\[\d+\])\s+(.*)$")


@dataclass
class Passage:
    id: str
    juris: str
    kind: str
    title: str
    cite: str
    date: str
    text: str
    repealed_by: str = ""


def garbled(body: str) -> float:
    words = body.split()
    bad = [w for w in words if re.search(r"[|~^#@]|[A-Za-z]\d[A-Za-z]", w)]
    return len(bad) / max(len(words), 1)


def parse(raw: str) -> tuple[dict, list[tuple[str, str]], str]:
    """Returns header, (pinpoint, text) pairs and the rejection reason, empty when accepted."""
    head_text, _, body = raw.partition("\n\n")
    head = {k.strip(): v.strip() for k, _, v in (line.partition(":") for line in head_text.splitlines())}
    missing = [k.lower() for k in REQUIRED if not head.get(k)]
    if missing:
        return head, [], f"missing {', '.join(missing)}"
    share = garbled(body)
    if share > 0.15:
        return head, [], f"unreadable scan: {share:.0%} of words are damaged"
    paras = [m.groups() for line in body.splitlines() if (m := PIN.match(line.strip()))]
    if not paras:
        return head, [], "no numbered sections or paragraphs found"
    return head, [(pin, " ".join(text.split())) for pin, text in paras], ""


def fingerprint(paras: list[tuple[str, str]]) -> str:
    return hashlib.sha256(" ".join(f"{p} {t}" for p, t in paras).lower().encode()).hexdigest()


def run(raws: list[tuple[str, str]], passages: dict[str, Passage], seen: dict[str, str]) -> list[dict]:
    """Adds accepted filings to `passages` and returns one report row per file."""
    rows = []
    for name, raw in raws:
        head, paras, reason = parse(raw)
        row = {"file": name, "citation": head.get("CITATION", ""), "jurisdiction": head.get("JURISDICTION", ""),
               "status": "added", "detail": ""}
        rows.append(row)
        if reason:
            row.update(status="held for review", detail=reason)
            continue
        mark = fingerprint(paras)
        if mark in seen:
            row.update(status="duplicate", detail=f"same text as {seen[mark]}")
            continue
        seen[mark] = name
        for pin, text in paras:
            pid = f"{head['CITATION']} {pin}"
            passages[pid] = Passage(pid, head["JURISDICTION"], head["TYPE"], head["TITLE"], head["CITATION"],
                                    head["DATE"], text)
        detail = f"{len(paras)} passage(s)"
        if target := head.get("REPEALS"):
            if target in passages:
                passages[target].repealed_by = head["CITATION"]
                detail += f", replaces {target}"
            else:
                row["status"] = "added, check"
                detail += f", repeals {target} which is not in the library"
        row["detail"] = detail
    return rows


def files(folder: str) -> list[tuple[str, str]]:
    return [(p.name, p.read_text()) for p in sorted((DATA / folder).glob("*.txt"))]


def load(with_week: bool) -> tuple[dict[str, Passage], list[dict]]:
    passages: dict[str, Passage] = {}
    seen: dict[str, str] = {}
    run(files("library"), passages, seen)
    rows = run(files("inbox"), passages, seen) if with_week else []
    return passages, rows


def load_test(n: int = 3000) -> list[tuple[str, str]]:
    """Generated filings with a known share of re-publications and damaged scans."""
    out = []
    for i in range(n):
        k = i - 1 if i % 20 == 19 else i
        body = f"s.1 Licence class {k} holders must file return {k} within {k % 60 + 1} days of the quarter end."
        if i % 50 == 7:
            body = "s.1 Th3 h0ld3r~ mu|t f1l3 ## r3t^rn w1th1n || d@ys"
        head = f"TYPE: Regulatory notice\nJURISDICTION: Kenya\nCITATION: GEN {i}\nTITLE: Generated filing"
        out.append((f"gen-{i}", f"{head}\nDATE: 2026-12-18\n\n{body}\n"))
    return out
