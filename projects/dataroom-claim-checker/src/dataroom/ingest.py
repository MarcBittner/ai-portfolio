"""Schema-inferring ingestion. Nothing is dropped silently: every skipped row is quarantined with a reason."""

import csv
import io
import json
import re
from dataclasses import dataclass, field

MON = {m: i + 1 for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"])}
SUFFIXES = {"inc", "llc", "llp", "ltd", "co", "corp", "group", "the"}
SYNONYMS = {
    "customer": {"customer", "cust", "client", "account", "company", "name", "legal_name"},
    "period": {"mth", "month", "period", "date"},
    "amount": {"mrr", "revenue", "amount", "billed", "usd", "open"},
    "segment": {"segment", "industry", "vertical"},
    "days": {"days", "dpd", "overdue"},
    "id": {"id", "invoice", "account_id"},
}
QUARTER = re.compile(r"^q[1-4][-_ ]?(\d{2}|\d{4})$", re.I)


@dataclass(frozen=True)
class Cfg:
    dedupe: bool = True
    paren_negative: bool = True
    entity_norm: bool = True
    nrr_cohort: bool = True


@dataclass
class Quarantined:
    line: int
    raw: str
    reason: str


@dataclass
class FileReport:
    name: str
    kind: str
    role: str = ""
    delimiter: str = ""
    encoding: str = "utf-8"
    rows_in: int = 0
    rows_ok: int = 0
    mapping: dict = field(default_factory=dict)
    quarantined: list = field(default_factory=list)
    duplicates: int = 0
    notes: list = field(default_factory=list)


@dataclass
class Room:
    cfg: Cfg
    reports: dict
    billing: list
    accounts: list
    pnl: list
    ar: list
    deck: str


def norm_entity(name: str, cfg: Cfg = Cfg()) -> str:
    s = re.sub(r"[^a-z0-9 ]", " ", name.lower())
    if not cfg.entity_norm:
        return name.strip().lower()
    return " ".join(t for t in s.split() if t not in SUFFIXES)


def parse_money(v: str, cfg: Cfg = Cfg()) -> float | None:
    s = v.strip().replace("$", "").replace(",", "").replace(" ", "")
    neg = s.startswith("(") and s.endswith(")")
    s = s.strip("()")
    if not re.fullmatch(r"-?\d+(\.\d+)?", s):
        return None
    x = float(s)
    return -abs(x) if neg and cfg.paren_negative else x


def month_shape(v: str) -> tuple[int, int] | None:
    s = v.strip()
    for pat, order in ((r"(\d{4})-(\d{1,2})(?:-\d{1,2})?$", "ym"), (r"(\d{1,2})/(\d{4})$", "my")):
        m = re.fullmatch(pat, s)
        if m:
            a, b = int(m.group(1)), int(m.group(2))
            return (a, b) if order == "ym" else (b, a)
    m = re.fullmatch(r"([A-Za-z]{3})[a-z]*[- ](\d{2}|\d{4})", s)
    if m and m.group(1).lower() in MON:
        y = int(m.group(2))
        return (y if y > 99 else 2000 + y, MON[m.group(1).lower()])
    return None


def parse_month(v: str) -> str | None:
    ym = month_shape(v)
    return f"{ym[0]}-{ym[1]:02d}" if ym and 1 <= ym[1] <= 12 else None


def decode(raw: bytes) -> tuple[str, str]:
    for enc in ("utf-8-sig", "latin-1"):
        try:
            return raw.decode(enc).replace("\r\n", "\n").replace("\r", "\n"), enc
        except UnicodeDecodeError:
            continue
    raise ValueError("undecodable")


def sniff_delimiter(text: str) -> str:
    head = [ln for ln in text.split("\n") if ln.strip()][:5]
    best, score = ",", -1
    for d in (",", "\t", ";", "|"):
        counts = [ln.count(d) for ln in head]
        s = min(counts) if counts and counts[0] > 0 else 0
        if s > score:
            best, score = d, s
    return best


def header_score(header: str, concept: str) -> float:
    toks = set(re.split(r"[^a-z0-9_]+", header.lower()))
    if concept == "id" and (header.lower().endswith("_id") or header.lower() == "invoice"):
        return 1.0
    if concept == "customer" and header.lower().endswith("_id"):
        return 0.0
    return 1.0 if toks & SYNONYMS[concept] else 0.0


def value_score(vals: list[str], concept: str, cfg: Cfg) -> float:
    vals = [v for v in vals if v.strip()]
    if not vals:
        return 0.0
    n = len(vals)
    if concept == "amount":
        return sum(parse_money(v, cfg) is not None for v in vals) / n
    if concept == "period":
        return sum(month_shape(v) is not None for v in vals) / n
    if concept == "days":
        return sum(v.strip().isdigit() and int(v) < 400 for v in vals) / n
    strs = [v for v in vals if parse_money(v, cfg) is None and month_shape(v) is None]
    if concept == "id":
        return 0.0 if len(set(vals)) < n else 0.7 * (sum(any(c.isdigit() for c in v) for v in vals) / n)
    if concept in ("customer", "segment"):
        return 0.7 * len(strs) / n
    return 0.0


def infer_mapping(header: list[str], rows: list[list[str]], cfg: Cfg) -> dict:
    cols = {h: [r[i] if i < len(r) else "" for r in rows] for i, h in enumerate(header)}
    cand = []
    for h, vals in cols.items():
        for c in SYNONYMS:
            hs, vs = header_score(h, c), value_score(vals, c, cfg)
            cand.append((0.5 * hs + 0.5 * vs if hs or vs > 0.6 else 0.0, c, h))
    cand.sort(key=lambda t: -t[0])
    mapping, used = {}, set()
    for s, c, h in cand:
        if s >= 0.45 and c not in mapping and h not in used:
            mapping[c] = {"column": h, "confidence": round(s, 2),
                          "how": "header + values" if header_score(h, c) else "values only"}
            used.add(h)
    if "period" in mapping and "amount" in mapping and "customer" not in mapping:
        left = [h for h in header if h not in used]
        if len(left) == 1:
            mapping["customer"] = {"column": left[0], "confidence": 0.6,
                                   "how": "by elimination: the only unmapped text column"}
    return mapping


def read_table(text: str, delim: str) -> tuple[list[str], list[tuple[int, str, list[str]]]]:
    lines = text.split("\n")
    header = None
    out = []
    for i, ln in enumerate(lines, 1):
        if not ln.strip():
            if header is not None:
                out.append((i, ln, []))
            continue
        cells = next(csv.reader(io.StringIO(ln), delimiter=delim))
        if header is None:
            header = [c.strip() for c in cells]
        else:
            out.append((i, ln, cells))
    while out and not out[-1][2]:
        out.pop()
    return header or [], out


def role_of(header: list[str], mapping: dict) -> str:
    if sum(bool(QUARTER.match(h.strip())) for h in header) >= 2:
        return "pnl_wide"
    keys = set(mapping)
    if {"customer", "period", "amount"} <= keys:
        return "billing"
    if {"customer", "days", "amount"} <= keys:
        return "ar_aging"
    return "unknown"


def ingest_table(name: str, raw: bytes, cfg: Cfg, rep: FileReport, out: dict) -> None:
    text, rep.encoding = decode(raw)
    rep.delimiter = sniff_delimiter(text)
    header, rows = read_table(text, rep.delimiter)
    live = [r for _, _, r in rows if r]
    rep.rows_in = len(rows)
    mapping = infer_mapping(header, live, cfg)
    rep.role = role_of(header, mapping)
    rep.mapping = {k: v for k, v in mapping.items()}
    seen = set()
    for ln, rawline, cells in rows:
        if not cells:
            rep.quarantined.append(Quarantined(ln, "", "blank row"))
            continue
        if cells[0].strip().lower() in ("total", "subtotal", "grand total"):
            rep.quarantined.append(Quarantined(ln, rawline, "summary row (not data)"))
            continue
        if cfg.dedupe and rep.role == "billing":
            if rawline.strip() in seen:
                rep.duplicates += 1
                continue
            seen.add(rawline.strip())
        cell = {h: (cells[i].strip() if i < len(cells) else "") for i, h in enumerate(header)}
        if rep.role == "billing":
            c = cell[mapping["customer"]["column"]]
            pv = cell[mapping["period"]["column"]]
            av = cell[mapping["amount"]["column"]]
            month, amt = parse_month(pv), parse_money(av, cfg)
            if month is None:
                shape = month_shape(pv)
                why = f"month {shape[1]} is out of range" if shape else f"unreadable month '{pv}'"
                rep.quarantined.append(Quarantined(ln, rawline, why))
            elif amt is None:
                rep.quarantined.append(Quarantined(ln, rawline, f"unreadable amount '{av}'"))
            else:
                out["billing"].append({"customer": c, "key": norm_entity(c, cfg), "month": month,
                                       "mrr": amt, "line": ln})
                rep.rows_ok += 1
        elif rep.role == "ar_aging":
            av = cell[mapping["amount"]["column"]]
            amt = parse_money(av, cfg)
            if amt is None:
                rep.quarantined.append(Quarantined(ln, rawline, f"unreadable amount '{av}'"))
                out["ar_unreadable"].append({"customer": cell[mapping["customer"]["column"]],
                                             "days": int(cell[mapping["days"]["column"]]), "line": ln})
            else:
                out["ar"].append({"invoice": cell[mapping["id"]["column"]] if "id" in mapping else "",
                                  "customer": cell[mapping["customer"]["column"]],
                                  "key": norm_entity(cell[mapping["customer"]["column"]], cfg),
                                  "days": int(cell[mapping["days"]["column"]]), "amount": amt, "line": ln})
                rep.rows_ok += 1
        elif rep.role == "pnl_wide":
            line = cells[0].strip()
            for h, v in cell.items():
                if QUARTER.match(h):
                    amt = parse_money(v, cfg)
                    if amt is None:
                        rep.quarantined.append(Quarantined(ln, rawline, f"unreadable amount '{v}'"))
                    else:
                        q = re.sub(r"[-_ ]", "-", h.upper())
                        out["pnl"].append({"line": line, "quarter": q, "amount": amt, "src": ln})
            rep.rows_ok += 1
    if rep.role == "pnl_wide":
        rep.notes.append("wide layout: one column per quarter, unpivoted to (line, quarter, amount)")
    if rep.role == "unknown":
        rep.notes.append("no recognizable role; file not used")


def ingest_json(raw: bytes, cfg: Cfg, rep: FileReport, out: dict) -> None:
    text, rep.encoding = decode(raw)
    doc = json.loads(text)
    items = doc if isinstance(doc, list) else next(
        (v for v in doc.values() if isinstance(v, list) and v and isinstance(v[0], dict)), [])
    rep.rows_in = len(items)
    header = list(items[0]) if items else []
    rows = [[str(it.get(h, "")) for h in header] for it in items]
    mapping = infer_mapping(header, rows, cfg)
    rep.mapping = mapping
    if {"customer", "segment"} <= set(mapping):
        rep.role = "accounts"
        for i, r in enumerate(rows):
            name = r[header.index(mapping["customer"]["column"])]
            out["accounts"].append({"customer": name, "key": norm_entity(name, cfg),
                                    "segment": r[header.index(mapping["segment"]["column"])], "line": i + 1})
            rep.rows_ok += 1
    else:
        rep.role = "unknown"
        rep.notes.append("no recognizable role; file not used")


def ingest(files: dict[str, bytes], cfg: Cfg = Cfg()) -> Room:
    out = {"billing": [], "accounts": [], "pnl": [], "ar": [], "ar_unreadable": []}
    reports, deck = {}, ""
    for name, raw in files.items():
        ext = name.rsplit(".", 1)[-1].lower()
        rep = FileReport(name, ext)
        reports[name] = rep
        try:
            if ext in ("csv", "tsv"):
                ingest_table(name, raw, cfg, rep, out)
            elif ext == "json":
                ingest_json(raw, cfg, rep, out)
            elif ext == "txt":
                deck, rep.encoding = decode(raw)
                rep.role = "management_claims"
                rep.rows_in = rep.rows_ok = len([ln for ln in deck.split("\n") if ln.strip()])
            else:
                rep.role = "unknown"
                rep.notes.append("unsupported file type")
        except (ValueError, KeyError, StopIteration) as e:
            rep.role = "unreadable"
            rep.notes.append(f"could not parse: {type(e).__name__}")
    seg = {a["key"]: a["segment"] for a in out["accounts"]}
    disp = {a["key"]: a["customer"] for a in out["accounts"]}
    for r in out["billing"]:
        r["segment"] = seg.get(r["key"])
        r["customer"] = disp.get(r["key"], r["customer"])
    for r in out["ar"]:
        r["customer"] = disp.get(r["key"], r["customer"])
    room = Room(cfg, reports, out["billing"], out["accounts"], out["pnl"], out["ar"], deck)
    room.ar_unreadable = out["ar_unreadable"]
    return room
