"""Four invented upstream sources and the ways each can change or fail."""

from __future__ import annotations

import csv
import html
import io
import json
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from datetime import datetime, timedelta

EPOCH = datetime(2027, 3, 1, 6, 0)
CYCLE = timedelta(hours=6)
WINDOW, NEW_PER_CYCLE, PAGE = 12, 4, 6
FIELDS = ("key", "title", "place", "observed", "value")
PLACES = ("Northport", "Eastquay", "Gull Harbor", "Amber Roads", "Kestrel Bay", "Southmole")


@dataclass(frozen=True)
class Source:
    id: str
    name: str
    kind: str
    names: dict  # canonical field -> column name before any change
    renamed: dict  # canonical field -> column name after the upstream changes it
    value_label: str
    users: int
    changes_every_min: int
    needed_within_min: int
    limit_per_hour: int
    cost_per_fetch: float
    titles: tuple = field(default=())


SOURCES = {s.id: s for s in (
    Source("notices", "Port arrival notices", "web page (HTML)",
           {"key": "Notice", "title": "Vessel", "place": "Port", "observed": "Arrived", "value": "Cargo (t)"},
           {"key": "Reference", "title": "Ship name", "place": "Berth area", "observed": "Date in",
            "value": "Declared load"},
           "cargo tonnes", 41, 60, 120, 60, 0.004, ("Marlin", "Petrel", "Osprey", "Tern", "Auk", "Skua")),
    Source("registry", "Vessel registry changes", "JSON API",
           {"key": "id", "title": "vessel_name", "place": "home_port", "observed": "updated", "value": "gross_tons"},
           {"key": "record_id", "title": "name", "place": "registry_port", "observed": "modified_at",
            "value": "tonnage"},
           "gross tons", 17, 1440, 2880, 600, 0.001, ("Halcyon", "Meridian", "Corvid", "Solace", "Lantern", "Vesper")),
    Source("warnings", "Navigation warnings", "XML feed",
           {"key": "guid", "title": "title", "place": "area", "observed": "published", "value": "radius_m"},
           {"key": "id", "title": "headline", "place": "region", "observed": "issued", "value": "radius"},
           "radius in metres", 63, 15, 30, 120, 0.0005,
           ("Buoy adrift", "Survey works", "Light out", "Dredging", "Exercise area", "Debris")),
    Source("tenders", "Port authority tenders", "third-party platform (CSV export)",
           {"key": "tender_id", "title": "subject", "place": "authority_port", "observed": "posted",
            "value": "amount_usd"},
           {"key": "ref", "title": "lot_title", "place": "port", "observed": "posted_on", "value": "est_value"},
           "amount in USD", 8, 720, 1440, 4, 0.12,
           ("Crane overhaul", "Pilot boat", "Fender supply", "Radar service", "Quay repair", "Fuel supply")),
)}

FAULTS = {
    "renamed": "columns renamed",
    "dates": "date format switched to day/month/year",
    "thousands": "numbers now sent in thousands, same column names",
    "partial": "second page returns 503",
    "rate_limit": "rate limit (429)",
    "auth": "access token expired (401)",
    "captcha": "login wall with CAPTCHA",
}


def published(src: Source, cycle: int) -> list[dict]:
    """What the source truly holds: a sliding window, so consecutive fetches overlap."""
    last = WINDOW + cycle * NEW_PER_CYCLE
    seed = list(SOURCES).index(src.id)
    rows = []
    for n in range(last - WINDOW, last):
        rows.append({
            "key": f"{src.id[:3].upper()}-{1000 + n}",
            "title": f"{src.titles[(n + seed) % 6]} {n}",
            "place": PLACES[(n * 5 + seed) % 6],
            "observed": (EPOCH - timedelta(days=4) + timedelta(hours=n * 3 // 2)).strftime("%Y-%m-%d"),
            "value": 4000 + (n * 7919 + seed * 131) % 55 * 1000,
        })
    return rows


def render(src: Source, rows: list[dict], faults: set[str]) -> str:
    names = src.renamed if "renamed" in faults else src.names
    out = []
    for r in rows:
        o = dict(r)
        if "dates" in faults:
            o["observed"] = datetime.strptime(o["observed"], "%Y-%m-%d").strftime("%d/%m/%Y")
        if "thousands" in faults:
            o["value"] = o["value"] // 1000
        out.append({names[f]: str(o[f]) for f in FIELDS})
    cols = [names[f] for f in FIELDS]
    if src.id == "notices":
        head = "".join(f"<th>{html.escape(c)}</th>" for c in cols)
        body = "".join("<tr>" + "".join(f"<td>{html.escape(r[c])}</td>" for c in cols) + "</tr>" for r in out)
        return f"<table><tr>{head}</tr>{body}</table>"
    if src.id == "registry":
        return json.dumps({"total": len(out), "items": out}, indent=1)
    if src.id == "warnings":
        items = "".join("<item>" + "".join(f"<{c}>{html.escape(r[c])}</{c}>" for c in cols) + "</item>\n" for r in out)
        return f"<feed>\n{items}</feed>"
    buf = io.StringIO()
    w = csv.DictWriter(buf, cols, lineterminator="\n")
    w.writeheader()
    w.writerows(out)
    return buf.getvalue()


def parse(source_id: str, body: str) -> list[dict]:
    """Raw page to dicts keyed by the source's own column names."""
    if source_id == "notices":
        trs = re.findall(r"<tr>(.*?)</tr>", body, re.S)
        if not trs:
            return []
        head = [html.unescape(c) for c in re.findall(r"<th>(.*?)</th>", trs[0])]
        return [dict(zip(head, (html.unescape(c) for c in re.findall(r"<td>(.*?)</td>", t)), strict=False))
                for t in trs[1:]]
    if source_id == "registry":
        return json.loads(body)["items"]
    if source_id == "warnings":
        return [{c.tag: c.text or "" for c in item} for item in ET.fromstring(body)]
    return list(csv.DictReader(io.StringIO(body)))
