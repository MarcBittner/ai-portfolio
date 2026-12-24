"""Reads vendor advisories (CSAF 2.0), a known exploited list (KEV JSON) and actor data (STIX 2.1), and shows them as of a date."""

import json
import re
from dataclasses import dataclass, field
from datetime import date

from .steps import named
from .versions import Range, parse_ranges

MAX_DOCUMENTS = 200
_UPDATE_TO = re.compile(r"\b(?:update|upgrade)\b[^.;\n]{0,40}?\bto\s+(?:version\s+)?v?(\d+(?:\.\d+){1,3})\b", re.I)


class SourceError(ValueError):
    pass


@dataclass
class Step:
    names: list[str]
    text: str


@dataclass
class Flaw:
    cve: str
    affected: list[Range] = field(default_factory=list)
    fixed: list[str] = field(default_factory=list)
    unaffected: list[str] = field(default_factory=list)
    steps: list[Step] = field(default_factory=list)
    exploit_note: str = ""
    score: float | None = None
    unreadable: list[str] = field(default_factory=list)


@dataclass
class Advisory:
    id: str
    revision: str
    date: str
    title: str
    summary: str
    products: list[str]
    flaws: dict[str, Flaw]

    @property
    def ref(self) -> str:
        return f"{self.id} revision {self.revision}"


@dataclass
class Listed:
    cve: str
    product: str
    added: str
    due: str
    ransomware: bool
    action: str

    @property
    def ref(self) -> str:
        return f"Known exploited list, {self.cve}"


@dataclass
class Actor:
    name: str
    aliases: list[str]
    since: str
    techniques: dict[str, str] = field(default_factory=dict)
    cves: dict[str, str] = field(default_factory=dict)

    @property
    def ref(self) -> str:
        return f"Actor data, {self.name}"


def _day(value, where: str, needed: bool = True) -> str:
    text = str(value or "")[:10]
    try:
        return date.fromisoformat(text).isoformat()
    except ValueError:
        if not value and not needed:
            return ""
        raise SourceError(f"{where} needs a date such as 2026-05-25.") from None


def _list(value) -> list:
    return [x for x in value if isinstance(x, dict)] if isinstance(value, list) else []


def _read_csaf(doc: dict) -> Advisory:
    head = doc["document"]
    tracking = head.get("tracking") if isinstance(head, dict) else None
    if not isinstance(tracking, dict) or not tracking.get("id"):
        raise SourceError("The advisory has no document.tracking.id.")
    name = str(tracking["id"])
    leaves: dict[str, tuple[str, str]] = {}
    products: list[str] = []

    def walk(branches, depth: int = 0) -> None:
        if depth > 30:
            raise SourceError(f"{name}: the product tree is too deep.")
        for b in _list(branches):
            if b.get("category") == "product_name" and b.get("name"):
                products.append(str(b["name"]))
            if isinstance(b.get("product"), dict):
                leaves[str(b["product"].get("product_id"))] = (str(b.get("category")), str(b.get("name")))
            walk(b.get("branches"), depth + 1)

    tree = doc.get("product_tree")
    walk(tree.get("branches") if isinstance(tree, dict) else None)
    flaws: dict[str, Flaw] = {}
    for v in _list(doc.get("vulnerabilities")):
        if not v.get("cve"):
            continue
        f = Flaw(str(v["cve"]).upper())
        status = v.get("product_status") if isinstance(v.get("product_status"), dict) else {}

        def ids(group: str, status=status) -> list[tuple[str, str]]:
            found = status.get(group)
            return [leaves[str(i)] for i in found if str(i) in leaves] if isinstance(found, list) else []

        for _, text in ids("known_affected"):
            try:
                f.affected += parse_ranges(text)
            except ValueError:
                f.unreadable.append(text)
        f.fixed = [t for c, t in ids("fixed") + ids("first_fixed") if c == "product_version" and re.match(r"v?\d", t, re.I)]
        f.unaffected = [t for c, t in ids("known_not_affected") if c == "product_version" and re.match(r"v?\d", t, re.I)]
        for r in _list(v.get("remediations")):
            if not status.get("fixed") and not status.get("first_fixed") and r.get("category") == "vendor_fix":
                f.fixed += [x for x in _UPDATE_TO.findall(str(r.get("details", ""))) if x not in f.fixed]
            if r.get("category") in ("mitigation", "workaround") and r.get("details"):
                f.steps.append(Step(named(str(r["details"])), str(r["details"])))
        f.exploit_note = " ".join(str(t.get("details", "")) for t in _list(v.get("threats")) if t.get("category") == "exploit_status")
        scores = [s[k].get("baseScore") for s in _list(v.get("scores")) for k in ("cvss_v4", "cvss_v3") if isinstance(s.get(k), dict)]
        f.score = max((float(s) for s in scores if isinstance(s, int | float) and 0 <= s <= 10), default=None)
        flaws[f.cve] = f
    notes = _list(head.get("notes"))
    summary = next((str(n.get("text", "")) for n in notes if n.get("category") == "summary"), "")
    return Advisory(
        name,
        str(tracking.get("version", "1")),
        _day(tracking.get("current_release_date"), f"{name}: current_release_date"),
        str(head.get("title", name)),
        summary,
        products,
        flaws,
    )


def _read_kev(doc: dict) -> list[Listed]:
    out = []
    for e in _list(doc.get("vulnerabilities")):
        cve = str(e.get("cveID", "")).upper()
        if not cve:
            raise SourceError("An entry in the known exploited list has no cveID.")
        product = f"{e.get('vendorProject', '')} {e.get('product', '')}".strip()
        out.append(
            Listed(
                cve,
                product,
                _day(e.get("dateAdded"), f"{cve}: dateAdded"),
                _day(e.get("dueDate"), f"{cve}: dueDate", needed=False),
                str(e.get("knownRansomwareCampaignUse", "")).lower() == "known",
                str(e.get("requiredAction", "")),
            )
        )
    return out


def _external(obj: dict, source: str) -> str:
    return next(
        (str(r.get("external_id", "")) for r in _list(obj.get("external_references")) if r.get("source_name") == source),
        "",
    )


def _read_stix(doc: dict) -> list[Actor]:
    objects = {str(o.get("id")): o for o in _list(doc.get("objects")) if not o.get("revoked")}
    actors: dict[str, Actor] = {}
    for i, o in objects.items():
        if o.get("type") in ("intrusion-set", "threat-actor") and o.get("name"):
            aliases = o["aliases"] if isinstance(o.get("aliases"), list) else []
            actors[i] = Actor(str(o["name"]), [str(a) for a in aliases], _day(o.get("created"), str(o["name"]), needed=False))
    for o in objects.values():
        a, target = actors.get(str(o.get("source_ref"))), objects.get(str(o.get("target_ref")))
        if o.get("type") != "relationship" or not a or not target:
            continue
        when = _day(o.get("created"), a.name, needed=False)
        if target.get("type") == "attack-pattern" and (tid := _external(target, "mitre-attack")):
            a.techniques[tid] = when
        elif target.get("type") == "vulnerability":
            a.cves[(_external(target, "cve") or str(target.get("name", ""))).upper()] = when
    return list(actors.values())


@dataclass
class View:
    """What the sources said on one day."""

    day: str
    advisories: list[Advisory]
    listed: dict[str, Listed]
    has_list: bool
    actors: dict[str, Actor]

    def on(self, cve: str) -> list[tuple[Advisory, Flaw]]:
        return [(a, a.flaws[cve]) for a in self.advisories if cve in a.flaws]

    def knows(self, cve: str) -> bool:
        return cve in self.listed or bool(self.on(cve))


@dataclass
class Pack:
    advisories: list[Advisory] = field(default_factory=list)
    listed: list[Listed] = field(default_factory=list)
    has_list: bool = False
    actors: list[Actor] = field(default_factory=list)

    @property
    def days(self) -> list[str]:
        found = {a.date for a in self.advisories} | {e.added for e in self.listed} | {a.since for a in self.actors}
        return sorted(found - {""})

    @property
    def newest(self) -> str:
        return self.days[-1] if self.days else date.today().isoformat()

    def actor_names(self) -> dict[str, str]:
        return {n.lower(): a.name for a in self.actors for n in (a.name, *a.aliases) if n.strip()}

    def product_names(self) -> dict[str, str]:
        names = [p for a in self.advisories for p in a.products] + [e.product for e in self.listed]
        return {n.lower(): n for n in names if len(n) > 3}

    def view(self, day: str) -> View:
        latest: dict[str, Advisory] = {}
        for a in sorted(self.advisories, key=lambda a: a.date):
            if a.date <= day:
                latest[a.id] = a
        actors = {
            a.name: Actor(
                a.name,
                a.aliases,
                a.since,
                {t: d for t, d in a.techniques.items() if d <= day},
                {c: d for c, d in a.cves.items() if d <= day},
            )
            for a in self.actors
            if a.since <= day
        }
        return View(day, list(latest.values()), {e.cve: e for e in self.listed if e.added <= day}, self.has_list, actors)


def read_documents(text: str) -> list[dict]:
    """Accepts one JSON document, a JSON array, or several documents one after another."""
    decoder, at, out = json.JSONDecoder(), 0, []
    while True:
        while at < len(text) and text[at] in " \t\r\n,\ufeff":
            at += 1
        if at >= len(text):
            break
        try:
            value, at = decoder.raw_decode(text, at)
        except (json.JSONDecodeError, RecursionError) as e:
            line = text.count("\n", 0, getattr(e, "pos", at)) + 1
            raise SourceError(f"The sources are not valid JSON near line {line}.") from None
        out += value if isinstance(value, list) else [value]
    try:
        json.dumps(out, ensure_ascii=False).encode()
    except (UnicodeEncodeError, RecursionError):
        raise SourceError("The sources hold characters or nesting that cannot be read.") from None
    if not out:
        raise SourceError("There is no source document here.")
    return out


def build(docs: list) -> Pack:
    if len(docs) > MAX_DOCUMENTS:
        raise SourceError(f"At most {MAX_DOCUMENTS} source documents can be loaded.")
    pack = Pack()
    for n, doc in enumerate(docs, 1):
        try:
            if isinstance(doc, dict) and "document" in doc:
                pack.advisories.append(_read_csaf(doc))
            elif isinstance(doc, dict) and doc.get("type") == "bundle":
                pack.actors += _read_stix(doc)
            elif isinstance(doc, dict) and "vulnerabilities" in doc:
                pack.has_list = True
                pack.listed += _read_kev(doc)
            else:
                raise SourceError("It is not a CSAF advisory, a known exploited list or a STIX bundle.")
        except SourceError as e:
            raise SourceError(f"Source document {n}: {e}") from None
    return pack


def describe(pack: Pack) -> list[dict]:
    rows = []
    for a in pack.advisories:
        for f in a.flaws.values():
            says = [
                f"Affected: {'; '.join(map(str, f.affected)) or 'not stated'}.",
                f"Fixed in {', '.join(f.fixed)}." if f.fixed else "No fixed version named.",
                f.exploit_note,
                *(s.text for s in f.steps),
                *(f"The range '{u}' could not be read." for u in f.unreadable),
            ]
            rows.append(
                {
                    "ref": a.ref,
                    "date": a.date,
                    "about": f"{f.cve}, {', '.join(a.products)}",
                    "says": " ".join(s for s in says if s),
                }
            )
    for e in pack.listed:
        use = "Known" if e.ransomware else "Unknown"
        rows.append(
            {
                "ref": "Known exploited list",
                "date": e.added,
                "about": f"{e.cve}, {e.product}",
                "says": f"Due {e.due or 'date not given'}. Ransomware use: {use}. {e.action}",
            }
        )
    for a in pack.actors:
        rows.append(
            {
                "ref": "Actor data",
                "date": a.since,
                "about": ", ".join(dict.fromkeys([a.name, *a.aliases])),
                "says": f"Uses {', '.join(a.techniques) or 'no recorded technique'}. Targets {', '.join(a.cves) or 'no recorded flaw'}.",
            }
        )
    return sorted(rows[:400], key=lambda r: r["date"])
