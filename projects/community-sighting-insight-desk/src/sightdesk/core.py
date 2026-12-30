"""Indicators, clusters, cited summaries and the sentence check. No model and no storage."""
import hashlib
import re

SEED = [
    ("S-101", "Regional clinic", "Staff got a payroll notice linking to hxxps://payroll-update[.]example/login. The page posts to 203.0.113.44."),
    ("S-102", "County library", "Mail from hr@payroll-update[.]example asked people to sign in again. Two staff clicked."),
    ("S-103", "Water utility", "Firewall shows repeated outbound connections to 203.0.113.44 from one finance laptop."),
    ("S-104", "School district", "Edge VPN appliance probed for CVE-2099-10421 from 198.51.100.7 overnight."),
    ("S-105", "Regional clinic", "Web server logs show CVE-2099-10421 exploit attempts from 198.51.100.7 and 198.51.100.9."),
    ("S-106", "Credit union", "A dropped file with SHA-256 9f2c4e1ab7d35508c6e2f4b1a09d7c3e5b8a6f40d2c1e9b7a5f3d1c0e8b6a4f2 called back to sync.cdn-files[.]example."),
    ("S-107", "Port authority", "Unexpected DNS lookups for sync.cdn-files[.]example from a kiosk."),
    ("S-108", "Food bank", "One scan of our donation page from 192.0.2.200. Nothing else seen."),
]

_PATTERNS = [
    ("cve", re.compile(r"\bCVE-\d{4}-\d{4,7}\b", re.I)),
    ("sha256", re.compile(r"\b[a-f0-9]{64}\b", re.I)),
    ("ip", re.compile(r"(?<![\d.])(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)(?!\.?\d)")),
    ("domain", re.compile(r"(?<![\w.-])(?:[a-z0-9](?:[a-z0-9-]{0,62})\.){1,6}(?:example|test|invalid|com|net|org|io|info|biz|ru|cn|xyz|top)(?![\w-]|\.\w)", re.I)),
]
BLOCKABLE = ("ip", "domain", "sha256")
NAMES = {"cve": "vulnerability", "sha256": "file hash", "ip": "address", "domain": "domain"}
ID = re.compile(r"\[(S-\d+)\]")


def refang(text: str) -> str:
    return re.sub(r"hxxp", "http", text.replace("[.]", ".").replace("(.)", "."), flags=re.I)


def defang(value: str) -> str:
    return value.replace(".", "[.]")


def indicators(text: str) -> list[tuple[str, str]]:
    text = refang(text)
    found = {(kind, m.group(0).upper() if kind == "cve" else m.group(0).lower()) for kind, rx in _PATTERNS for m in rx.finditer(text)}
    return sorted(found)


def observations(added: list[dict]) -> list[dict]:
    rows = [{"id": i, "reporter": r, "text": t, "added": False} for i, r, t in SEED]
    rows += [{"id": f"S-{201 + n}", "reporter": a["reporter"].strip(), "text": a["text"].strip(), "added": True} for n, a in enumerate(added)]
    for row in rows:
        row["indicators"] = indicators(row["text"])
    return rows


def _groups(rows: list[dict]) -> list[list[dict]]:
    parent = {r["id"]: r["id"] for r in rows}

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    first: dict = {}
    for r in rows:
        for ind in r["indicators"]:
            parent[root(r["id"])] = root(first.setdefault(ind, r["id"]))
    out: dict = {}
    for r in rows:
        if r["indicators"]:
            out.setdefault(root(r["id"]), []).append(r)
    return list(out.values())


def _cites(ids: list[str]) -> str:
    return "".join(f"[{i}]" for i in ids)


def _plural(n: int, one: str, many: str = "") -> str:
    return f"{n} {one if n == 1 else many or one + 's'}"


def cluster(members: list[dict]) -> dict:
    ids = [m["id"] for m in members]
    reporters = sorted({m["reporter"].casefold() for m in members})
    seen: dict = {}
    for m in members:
        for ind in m["indicators"]:
            seen.setdefault(ind, []).append(m)
    inds = [{"kind": k, "value": v, "shown": v if k in ("cve", "sha256") else defang(v), "sightings": [m["id"] for m in ms],
             "reporters": len({m["reporter"].casefold() for m in ms})} for (k, v), ms in sorted(seen.items())]
    n = len(reporters)
    confidence = "high" if n >= 3 else "medium" if n == 2 else "low"
    lines = [f"{_plural(n, 'reporter')} filed {_plural(len(ids), 'sighting')} that share indicators {_cites(ids)}."]
    for i in inds:
        if len(i["sightings"]) > 1:
            lines.append(f"The {NAMES[i['kind']]} {i['shown']} appears in {_plural(len(i['sightings']), 'sighting')} {_cites(i['sightings'])}.")
    block = [i for i in inds if i["kind"] in BLOCKABLE and i["reporters"] >= 2]
    for i in block:
        lines.append(f"Proposed action: block {i['shown']} {_cites(i['sightings'])}.")
    if not block:
        lines.append(f"Proposed action: watch only, because no blockable indicator has two independent reporters {_cites(ids)}.")
    top = max(inds, key=lambda i: (i["reporters"], i["kind"] != "sha256", i["value"]))
    return {"key": ids[0], "fingerprint": hashlib.sha256("|".join(f"{m['id']}:{m['reporter']}:{m['text']}" for m in members).encode()).hexdigest()[:12],
            "title": f"Activity around {top['shown']}", "sightings": ids, "reporters": n, "confidence": confidence,
            "indicators": inds, "block": [i["value"] for i in block], "summary": lines}


def board(added: list[dict], decisions: dict) -> dict:
    rows = observations(added)
    clusters = sorted((cluster(g) for g in _groups(rows)), key=lambda c: (-c["reporters"], -len(c["sightings"]), c["key"]))
    block: set = set()
    for c in clusters:
        d = decisions.get(c["key"])
        if not d:
            c["status"] = "waiting"
        elif d["fingerprint"] != c["fingerprint"]:
            c["status"] = "changed"
        else:
            c["status"] = d["verdict"]
        if c["status"] == "approved":
            block.update(c["block"])
    return {"observations": rows, "clusters": clusters, "block_list": sorted(block),
            "unmatched": [r["id"] for r in rows if not r["indicators"]]}


def check(text: str, group: dict, rows: list[dict]) -> list[dict]:
    """Each sentence must cite sightings of this cluster, name only indicators those sightings hold, and use only counts the code computed."""
    by_id = {r["id"]: r for r in rows if r["id"] in group["sightings"]}
    out = []
    text = text.strip()
    if not text.startswith("["):
        text = re.sub(r"([.!?])\s*((?:\[S-\d+\]\s*)+)", lambda m: f" {m.group(2).strip()}{m.group(1)} ", text)
    for sentence in filter(None, (s.strip() for s in re.split(r"(?<=[.!?])\s+(?=[A-Z\[])|\n+", text))):
        cited = ID.findall(sentence)
        why = ""
        unknown = [i for i in cited if i not in by_id]
        bare = ID.sub("", sentence)
        held = {ind for i in cited if i in by_id for ind in by_id[i]["indicators"]}
        named = indicators(bare)
        stray = [v for k, v in named if (k, v) not in held]
        rest = refang(bare)
        for _, rx in _PATTERNS:
            rest = rx.sub("", rest)
        counts = {len(group["sightings"]), group["reporters"], len(cited), len({by_id[i]["reporter"].casefold() for i in cited if i in by_id})}
        wrong = [x for x in re.findall(r"(?<![\w-])\d+(?![\w-])", rest) if int(x) not in counts]
        if not cited:
            why = "cites no sighting"
        elif unknown:
            why = f"cites {', '.join(unknown)}, not part of this cluster"
        elif stray:
            why = f"names {', '.join(map(defang, stray))}, which the cited sightings do not contain"
        elif wrong:
            why = f"states the number {', '.join(wrong)}, which the data does not support"
        out.append({"text": sentence, "ok": not why, "why": why})
    return out
