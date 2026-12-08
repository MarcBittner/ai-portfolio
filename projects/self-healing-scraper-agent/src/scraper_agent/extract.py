"""Extractor specs, value parsing, validation against schema and history, and induction."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

from bs4 import BeautifulSoup, Tag

from . import target

KIND_RE = {
    "ticker": re.compile(r"^[A-Z]{2,5}$"),
    "form": re.compile(r"^(8-K|10-Q|10-K|4)$"),
    "session": re.compile(r"^(BMO|AMC)$"),
    "date": re.compile(r"^\d{4}-\d{2}-\d{2}$"),
}
FORMATS = ("us", "eu")
NUM_RE = {"us": re.compile(r"^-?(\d{1,3}(,\d{3})+|\d+)(\.\d+)?$"),
          "eu": re.compile(r"^-?(\d{1,3}(\.\d{3})+|\d+)(,\d+)?$")}
NUMERIC = ("int", "money", "pct")
SYNONYMS = {"company": {"issuer", "name", "company"}, "shares": {"shares", "qty", "quantity"},
            "price": {"price", "last"}, "change_pct": {"change", "chg"},
            "headline": {"headline", "title"}, "filed": {"filed", "date"},
            "report_date": {"reports", "date"}, "eps_est": {"eps", "est"},
            "session": {"session", "time"}, "form": {"form", "type"}, "ticker": {"ticker", "symbol"}}


class ParseError(ValueError):
    pass


def parse_value(kind: str, text: str, fmt: str):
    t = (text or "").strip()
    if not t:
        raise ParseError("empty")
    if kind in NUMERIC:
        for junk in ("CHF", "$", "%", "+", " ", " "):
            t = t.replace(junk, "")
        t = t.replace("−", "-")
        if not NUM_RE[fmt].match(t):
            raise ParseError(f"not a {fmt}-format number: {text!r}")
        t = t.replace(",", "") if fmt == "us" else t.replace(".", "").replace(",", ".")
        try:
            v = float(t)
        except ValueError as e:
            raise ParseError(f"not a number: {text!r}") from e
        return round(v) if kind == "int" else v
    if kind == "date" and fmt == "eu":
        m = re.fullmatch(r"(\d{2})\.(\d{2})\.(\d{4})", t)
        if not m:
            raise ParseError(f"not a dd.mm.yyyy date: {text!r}")
        t = f"{m[3]}-{m[2]}-{m[1]}"
    rx = KIND_RE.get(kind)
    if rx and not rx.match(t):
        raise ParseError(f"not a {kind}: {text!r}")
    return t


def run_spec(html: str, spec: dict, kinds: dict[str, str]) -> dict:
    soup = BeautifulSoup(html, "html.parser")
    rows, errors = [], []
    nodes = soup.select(spec["rows"])
    for n in nodes:
        row = {}
        for f, kind in kinds.items():
            el = n.select_one(spec["fields"][f]) if f in spec["fields"] else None
            text = el.get_text(" ", strip=True) if el else ""
            try:
                row[f] = parse_value(kind, text, spec.get("normalize", {}).get(f, "us"))
            except ParseError as e:
                row[f] = None
                errors.append({"field": f, "reason": str(e)})
        rows.append(row)
    return {"rows": rows, "matched": len(nodes), "errors": errors}


def validate(result: dict, goal: str, history: list[dict]) -> list[dict]:
    g = target.GOALS[goal]
    rows, issues = result["rows"], []
    if not rows:
        return [{"code": "no_rows", "detail": "the row selector matched 0 elements"}]
    for f in g["fields"]:
        bad = [r for r in rows if r.get(f) is None]
        if bad:
            sample = next((e["reason"] for e in result["errors"] if e["field"] == f), "empty")
            issues.append({"code": "field_invalid", "field": f,
                           "detail": f"{f}: {len(bad)}/{len(rows)} rows unreadable ({sample})"})
    if history and not 0.75 <= len(rows) / len(history) <= 1.25:
        issues.append({"code": "count_drift",
                       "detail": f"{len(rows)} rows vs {len(history)} in the last good run"})
    past = {h["ticker"]: h for h in history}
    for f, kind in g["fields"].items():
        if kind not in ("int", "money"):
            continue
        pairs = [(r[f], past[r["ticker"]][f]) for r in rows
                 if r.get("ticker") in past and r.get(f) is not None]
        off = [p for p in pairs if not (p[1] and 1 / 3 <= abs(p[0] / p[1]) <= 3)]
        if pairs and len(off) / len(pairs) > 0.25:
            issues.append({"code": "value_drift", "field": f,
                           "detail": f"{f}: {len(off)}/{len(pairs)} values differ from history by more "
                                     f"than 3x (e.g. {off[0][0]} vs {off[0][1]})"})
    return issues


def pick_formats(html: str, spec: dict, goal: str, history: list[dict]) -> dict:
    """Per field, the first of us/eu under which the values parse and agree with history."""
    kinds = target.GOALS[goal]["fields"]
    spec = {**spec, "normalize": {}}
    for f, kind in kinds.items():
        if kind not in (*NUMERIC, "date"):
            continue
        for fmt in FORMATS:
            trial = {**spec, "normalize": {**spec["normalize"], f: fmt}}
            res = run_spec(html, trial, kinds)
            probs = [i for i in validate(res, goal, history) if i.get("field") == f]
            if not probs:
                spec["normalize"][f] = fmt
                break
        else:
            spec["normalize"][f] = "us"
    return spec


def _tok(s: str) -> set[str]:
    return set(re.findall(r"[a-z]+", s.lower()))


def _sel(el: Tag) -> str:
    cls = ".".join(el.get("class", []))
    return el.name + (f".{cls}" if cls else "")


def _leaves(row: Tag) -> list[Tag]:
    return [e for e in row.find_all(True) if not e.find(True) and e.get_text(strip=True)]


def _label(cell: Tag, row: Tag) -> str:
    for attr in ("data-label", "aria-label"):
        if cell.get(attr):
            return cell[attr]
    if row.name == "tr":
        tds = row.find_all(["td", "th"])
        table = row.find_parent("table")
        if cell in tds and table:
            heads = table.find_all("th")
            idx = tds.index(cell)
            if idx < len(heads):
                return heads[idx].get_text(strip=True)
    return ""


def _cell_selector(cell: Tag, row: Tag, label: str) -> str | None:
    cands = []
    if cell.get("data-label"):
        cands.append(f'[data-label="{cell["data-label"]}"]')
    cands += [f"{cell.name}.{c}" for c in cell.get("class", [])]
    sibs = [s for s in cell.parent.find_all(cell.name, recursive=False)]
    if cell.parent is row and sibs:
        cands.append(f"{cell.name}:nth-of-type({sibs.index(cell) + 1})")
    for c in cands:
        if row.select(c) == [cell]:
            return c
    return None


@dataclass
class Induced:
    spec: dict | None
    note: str


def induce(html: str, goal: str, history: list[dict]) -> Induced:
    g = target.GOALS[goal]
    kinds = g["fields"]
    soup = BeautifulSoup(html, "html.parser")
    groups: dict[tuple, list[Tag]] = {}
    for el in soup.find_all(True):
        if el.parent is not None:
            groups.setdefault((id(el.parent), el.name, tuple(el.get("class", []))), []).append(el)
    best, best_score = None, 0
    for members in groups.values():
        if len(members) < 3:
            continue
        mapping = _map_fields(members[0], kinds)
        score = len(mapping) * 100 + len(members)
        if len(mapping) == len(kinds) and score > best_score:
            best, best_score = (members, mapping), score
    if not best:
        return Induced(None, "no repeating group of rows with all schema fields was found")
    members, mapping = best
    first = members[0]
    fields = {}
    for f, cell in mapping.items():
        s = _cell_selector(cell, first, f)
        if not s:
            return Induced(None, f"no stable selector for field {f}")
        fields[f] = s
    anc = next((a for a in first.parents if a.get("class")), first.parent)
    rows_sel = f"{_sel(anc)} {_sel(first)}"
    if len(soup.select(rows_sel)) != len(members):
        rows_sel = _sel(first)
    spec = {"rows": rows_sel, "fields": fields, "normalize": {}}
    return Induced(pick_formats(html, spec, goal, history), "induced from repeating structure")


def _map_fields(row: Tag, kinds: dict[str, str]) -> dict[str, Tag]:
    cells = _leaves(row)
    labels = {id(c): _tok(_label(c, row)) for c in cells}
    mapping: dict[str, Tag] = {}
    for f in kinds:
        want = {t for t in SYNONYMS.get(f, set()) | _tok(f)}
        hit = [c for c in cells if labels[id(c)] & want and c not in mapping.values()]
        if hit:
            mapping[f] = hit[0]
    for f, kind in kinds.items():
        if f in mapping or kind in NUMERIC or kind == "text":
            continue
        for c in cells:
            if c in mapping.values():
                continue
            try:
                parse_value(kind, c.get_text(" ", strip=True), "eu" if "." in c.get_text() else "us")
            except ParseError:
                continue
            mapping[f] = c
            break
    return mapping


def spec_json(spec: dict | None) -> str:
    return json.dumps(spec, indent=2, sort_keys=True) if spec else "(none)"
