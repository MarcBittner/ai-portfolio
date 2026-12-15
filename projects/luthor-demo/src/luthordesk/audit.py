"""Hash-chained audit trail with CSV and PDF exports and a tamper check that works on an exported CSV."""

import csv
import hashlib
import io
import json
import textwrap
import time

FIELDS = ("seq", "at", "actor", "role", "action", "detail")
CSV_HEAD = ("asset_id", *FIELDS, "prev_hash", "hash")
MAX_CSV = 400_000


def digest(prev: str, event: dict) -> str:
    return hashlib.sha256((prev + json.dumps(event, sort_keys=True)).encode()).hexdigest()


def append(chain: list[dict], actor: str, role: str, action: str, detail: str) -> dict:
    prev = chain[-1]["hash"] if chain else ""
    event = {"seq": len(chain) + 1, "at": time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime()),
             "actor": actor, "role": role, "action": action, "detail": detail}
    chain.append({**event, "hash": digest(prev, event)})
    return chain[-1]


def verify(events: list[dict]) -> dict:
    prev = ""
    for i, e in enumerate(events, 1):
        if e["seq"] != i or digest(prev, {k: e[k] for k in FIELDS}) != e["hash"]:
            return {"ok": False, "bad_seq": i}
        prev = e["hash"]
    return {"ok": True, "bad_seq": None}


def head(events: list[dict]) -> str:
    return events[-1]["hash"] if events else ""


def _guard(s: str) -> str:
    return "'" + s if s[:1] in ("=", "+", "-", "@", "\t", "\r") else s


def _unguard(s: str) -> str:
    return s[1:] if s[:1] == "'" and s[1:2] in ("=", "+", "-", "@", "\t", "\r") else s


def to_csv(asset_id: str, events: list[dict]) -> str:
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(CSV_HEAD)
    prev = ""
    for e in events:
        w.writerow([asset_id, e["seq"], *(_guard(str(e[k])) for k in FIELDS[1:]), prev, e["hash"]])
        prev = e["hash"]
    return out.getvalue()


def verify_csv(text: str) -> dict:
    def bad(problem: str, seq: int | None = None) -> dict:
        return {"ok": False, "problem": problem, "bad_seq": seq, "events": 0, "head": "", "asset_id": ""}

    if len(text) > MAX_CSV:
        return bad("File too large.")
    try:
        rows = list(csv.DictReader(io.StringIO(text)))
    except csv.Error:
        return bad("Not a readable CSV.")
    if not rows or not set(CSV_HEAD) <= set(rows[0]):
        return bad("Not an audit export: columns are missing.")
    prev = ""
    for i, r in enumerate(rows, 1):
        try:
            seq = int(r["seq"])
        except (TypeError, ValueError):
            return bad(f"Row {i}: sequence number is not a number.", i)
        event = {"seq": seq, **{k: _unguard(r[k] or "") for k in FIELDS[1:]}}
        if r["asset_id"] != rows[0]["asset_id"]:
            return bad(f"Row {i}: belongs to a different asset.", i)
        if seq != i or (r["prev_hash"] or "") != prev or digest(prev, event) != r["hash"]:
            return bad(f"Event {i} does not match its hash: the record was changed or reordered.", i)
        prev = r["hash"]
    return {"ok": True, "problem": "", "bad_seq": None, "events": len(rows), "head": prev,
            "asset_id": rows[0]["asset_id"]}


def _esc(s: str) -> str:
    return s.encode("latin-1", "replace").decode("latin-1").replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def to_pdf(lines: list[str]) -> bytes:
    wrapped: list[str] = []
    for line in lines:
        wrapped += textwrap.wrap(line, 92, subsequent_indent="    ", break_long_words=True) or [""]
    pages = [wrapped[i:i + 62] for i in range(0, len(wrapped), 62)] or [[""]]
    objs: list[bytes] = [b"", b"", b"<< /Type /Font /Subtype /Type1 /BaseFont /Courier >>"]
    kids = []
    for page in pages:
        body = "BT /F1 8 Tf 36 806 Td 12 TL\n" + "\n".join(f"({_esc(ln)}) Tj T*" for ln in page) + "\nET"
        stream = body.encode("latin-1")
        content = len(objs) + 2
        objs.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents {content} 0 R "
                    f"/Resources << /Font << /F1 3 0 R >> >> >>".encode())
        objs.append(b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream")
        kids.append(f"{content - 1} 0 R")
    objs[0] = b"<< /Type /Catalog /Pages 2 0 R >>"
    objs[1] = f"<< /Type /Pages /Kids [{' '.join(kids)}] /Count {len(kids)} >>".encode()
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for i, o in enumerate(objs, 1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n".encode() + o + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode()
    for off in offsets:
        out += f"{off:010d} 00000 n \n".encode()
    out += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return bytes(out)
