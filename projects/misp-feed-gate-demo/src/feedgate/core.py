import csv
import hashlib
import io
import ipaddress
import json
import re
import zipfile
from datetime import date
from urllib.parse import urlsplit

from . import data

MAX_ATTRIBUTES = 500
LIFETIME_DAYS = {"ip": 60, "domain": 180, "url": 90, "md5": 730, "sha1": 730, "sha256": 730}
KINDS = {"ip-src": "ip", "ip-dst": "ip", "domain": "domain", "hostname": "domain", "url": "url",
         "md5": "md5", "sha1": "sha1", "sha256": "sha256"}
HASH_LENGTH = {"md5": 32, "sha1": 40, "sha256": 64}
RESOLVERS = {"8.8.8.8", "8.8.4.4", "1.1.1.1", "1.0.0.1", "9.9.9.9", "208.67.222.222"}
COMMON_DOMAINS = {"google.com", "microsoft.com", "windowsupdate.com", "apple.com", "amazonaws.com",
                  "cloudflare.com", "github.com", "office.com"}
EMPTY_HASHES = {hashlib.new(n, b"").hexdigest() for n in ("md5", "sha1", "sha256")}
INTERNAL = [ipaddress.ip_network(n) for n in
            ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "127.0.0.0/8", "169.254.0.0/16", "0.0.0.0/8",
             "224.0.0.0/4", "::1/128", "fc00::/7", "fe80::/10")]
LABEL = re.compile(r"[a-z0-9_]([a-z0-9_-]{0,61}[a-z0-9_])?")


def _domain(v: str) -> str | None:
    v = v.lower().rstrip(".")
    parts = v.split(".")
    ok = len(v) <= 253 and len(parts) > 1 and all(LABEL.fullmatch(p) for p in parts) and not parts[-1].isdigit()
    return v if ok else None


def normalise(kind: str, value: str) -> str | None:
    value = value.strip()
    if kind == "ip":
        try:
            ip = ipaddress.ip_address(value)
        except ValueError:
            return None
        return None if getattr(ip, "scope_id", None) else str(ip)
    if kind == "domain":
        return _domain(value)
    if kind == "url":
        if len(value) > 500 or not value.isascii() or not value.isprintable() or " " in value:
            return None
        try:
            u = urlsplit(value)
            host = u.hostname
        except ValueError:
            return None
        if u.scheme not in ("http", "https") or not host or not _domain(host):
            return None
        return value
    value = value.lower()
    return value if re.fullmatch(f"[0-9a-f]{{{HASH_LENGTH[kind]}}}", value) else None


def _listed(kind: str, value: str) -> str | None:
    if kind == "ip":
        if value in RESOLVERS:
            return "Public DNS resolver: ordinary traffic would alert all day"
        ip = ipaddress.ip_address(value)
        if any(ip in n for n in INTERNAL):
            return "Internal or reserved address: it names your own network, not the attacker"
    if kind in ("domain", "url"):
        host = value if kind == "domain" else urlsplit(value).hostname
        if kind == "domain" and any(host == d or host.endswith("." + d) for d in COMMON_DOMAINS):
            return "Widely used service: blocking or alerting on it breaks normal work"
    if value in EMPTY_HASHES:
        return "Hash of an empty file: every empty file matches"
    return None


def parse(text: str) -> tuple[str, list[dict]]:
    try:
        doc = json.loads(text)
    except (ValueError, RecursionError):
        raise ValueError("event: not valid JSON") from None
    event = doc.get("Event", doc) if isinstance(doc, dict) else None
    if not isinstance(event, dict):
        raise ValueError("event: expected a MISP event object")
    attrs = list(event.get("Attribute") or []) if isinstance(event.get("Attribute") or [], list) else []
    objects = event.get("Object")
    for o in objects if isinstance(objects, list) else []:
        if isinstance(o, dict) and isinstance(o.get("Attribute"), list):
            attrs += o["Attribute"]
    if not attrs:
        raise ValueError("event: no Attribute list found")
    if len(attrs) > MAX_ATTRIBUTES:
        raise ValueError(f"event: more than {MAX_ATTRIBUTES} attributes")
    if not all(isinstance(a, dict) for a in attrs):
        raise ValueError("event: every attribute must be an object")
    return str(event.get("info") or "Untitled event")[:200], attrs


def _seen(a: dict) -> date | None:
    for key in ("last_seen", "first_seen", "timestamp"):
        v = str(a.get(key) or "")
        try:
            return date.fromtimestamp(int(v)) if v.isdigit() else date.fromisoformat(v[:10])
        except (ValueError, OverflowError, OSError):
            continue
    return None


def screen(text: str, as_of: date, overrides: dict | None = None) -> dict:
    info, attrs = parse(text)
    overrides = overrides or {}
    rows, taken = [], set()
    for n, a in enumerate(attrs):
        raw_type, raw = str(a.get("type", "")), str(a.get("value", ""))[:600]
        kind = KINDS.get(raw_type)
        value = normalise(kind, raw) if kind else None
        tags = {str(t.get("name", "")).lower() for t in a.get("Tag") or [] if isinstance(t, dict)}
        seen = _seen(a)
        reason = None
        if not kind:
            reason = "Type has no rule in the four tools"
        elif value is None:
            reason = f"Not a well-formed {kind}"
        elif (kind, value) in taken:
            reason = "Duplicate of an earlier attribute"
        elif a.get("to_ids") not in (True, 1, "1"):
            reason = "Marked not for detection (to_ids is off)"
        elif listed := _listed(kind, value):
            reason = listed
        elif tags & {"tlp:red"}:
            reason = "TLP:RED: not to be copied into shared tools without the sender's permission"
        elif 'admiralty-scale:source-reliability="f"' in tags or 'admiralty-scale:source-reliability="e"' in tags:
            reason = "Source reliability is rated low or unknown"
        elif seen and (as_of - seen).days > LIFETIME_DAYS[kind]:
            reason = f"Last seen {(as_of - seen).days} days ago; an {kind} is trusted for {LIFETIME_DAYS[kind]}" \
                if kind == "ip" else f"Last seen {(as_of - seen).days} days ago; limit for a {kind} is {LIFETIME_DAYS[kind]}"
        if kind and value is not None:
            taken.add((kind, value))
        key = str(n)
        choice = overrides.get(key) if value is not None else None
        keep = choice == "keep" or (choice != "hold" and reason is None)
        rows.append({"key": key, "type": raw_type[:30], "kind": kind, "value": value or raw[:120],
                     "comment": str(a.get("comment") or "")[:160], "keep": keep, "valid": value is not None,
                     "reason": reason or "", "override": choice or ""})
    return {"info": info, "rows": rows}


def _text(s: str) -> str:
    """Free text that is safe inside a rule string, a CSV cell and a comment."""
    s = re.sub(r"[^A-Za-z0-9 .,:()/-]", " ", s)
    return " ".join(s.split())[:80].lstrip("-")


def _content(s: str) -> str:
    return "".join(c if c.isalnum() or c in "./-_?=&%+~," else f"|{ord(c):02X}|" for c in s)


def suricata(rows: list[dict], info: str) -> str:
    out = []
    for r in rows:
        kind, v = r["kind"], r["value"]
        msg = f'CTI {kind} - {_text(r["comment"] or info)}'
        sid = 1_000_000 + int(r["key"])
        tail = f"sid:{sid}; rev:1;)"
        if kind == "ip":
            out.append(f'alert ip $HOME_NET any -> [{v}] any (msg:"{msg}"; {tail}')
        elif kind == "domain":
            out.append(f'alert dns $HOME_NET any -> any any (msg:"{msg}"; dns.query; dotprefix; '
                       f'content:".{v}"; nocase; endswith; {tail}')
        elif kind == "url":
            u = urlsplit(v)
            path = (u.path or "/") + (f"?{u.query}" if u.query else "")
            proto = "http" if u.scheme == "http" else "tls"
            match = (f'http.host; content:"{u.hostname}"; http.uri; content:"{_content(path)}";' if proto == "http"
                     else f'tls.sni; content:"{u.hostname}"; nocase;')
            out.append(f'alert {proto} $HOME_NET any -> any any (msg:"{msg}"; {match} {tail}')
    return "\n".join(out) + ("\n" if out else "")


def yara(rows: list[dict], info: str) -> str:
    hashes = [r for r in rows if r["kind"] in HASH_LENGTH]
    if not hashes:
        return ""
    out = ['import "hash"', ""]
    for r in hashes:
        out += [f"rule cti_{r['kind']}_{r['key']}", "{", "    meta:",
                f'        description = "{_text(r["comment"] or info)}"', "    condition:",
                f'        hash.{r["kind"]}(0, filesize) == "{r["value"]}"', "}", ""]
    return "\n".join(out)


def splunk_lookup(rows: list[dict], info: str) -> str:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["indicator", "indicator_type", "description"])
    for r in rows:
        v = r["value"]
        if v.startswith(("=", "+", "-", "@")):
            v = "'" + v
        w.writerow([v, r["kind"], _text(r["comment"] or info)])
    return buf.getvalue()


SPL = """| tstats summariesonly=true count from datamodel=Network_Traffic by All_Traffic.src All_Traffic.dest
| rename All_Traffic.dest as indicator, All_Traffic.src as src
| lookup cti_indicators.csv indicator OUTPUT indicator_type description
| where indicator_type="ip"
"""


def elastic(rows: list[dict], info: str) -> str:
    fields = {"ip": "destination.ip", "domain": "dns.question.name", "url": "url.original",
              "md5": "file.hash.md5", "sha1": "file.hash.sha1", "sha256": "file.hash.sha256"}
    lines = []
    for kind, field in fields.items():
        values = [r["value"].replace("\\", "\\\\").replace('"', '\\"') for r in rows if r["kind"] == kind]
        if values:
            joined = " or ".join(f'"{v}"' for v in values)
            lines.append(json.dumps({"name": f"CTI {kind}: {_text(info)}", "type": "query", "language": "kuery",
                                     "query": f"{field}: ({joined})", "severity": "medium", "risk_score": 47,
                                     "description": f"Indicators of type {kind} that passed screening",
                                     "rule_id": f"cti-{kind}", "enabled": False}))
    return "\n".join(lines) + ("\n" if lines else "")


def files(result: dict) -> dict[str, str]:
    kept = [r for r in result["rows"] if r["keep"]]
    info = result["info"]
    out = {"suricata.rules": suricata(kept, info), "hashes.yar": yara(kept, info),
           "cti_indicators.csv": splunk_lookup(kept, info), "splunk_search.spl": SPL,
           "elastic_rules.ndjson": elastic(kept, info)}
    held = [r for r in result["rows"] if not r["keep"]]
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["type", "value", "why_held"])
    w.writerows([_text(r["type"]), _text(r["value"]), _text(r["reason"] or "Held by the analyst")] for r in held)
    out["held_back.csv"] = buf.getvalue()
    return out


def bundle(result: dict) -> bytes:
    """A zip with a SHA-256 list, so it can be checked after being carried to a network with no internet."""
    content = files(result)
    content["SHA256SUMS"] = "".join(f"{hashlib.sha256(b.encode()).hexdigest()}  {n}\n" for n, b in content.items())
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name, body in content.items():
            z.writestr(name, body)
    return buf.getvalue()


def replay(result: dict) -> dict:
    """Count alerts on the invented day of logs, with every indicator loaded and with only the kept ones."""
    seen = data.logs()

    def count(rows):
        wanted = {(r["kind"], r["value"]) for r in rows if r["valid"]}
        hits: dict[tuple, int] = {}
        for event in seen:
            if event in wanted:
                hits[event] = hits.get(event, 0) + 1
        return hits

    everything, kept = count(result["rows"]), count([r for r in result["rows"] if r["keep"]])
    return {"everything": sum(everything.values()), "screened": sum(kept.values()), "events": len(seen),
            "rows": [{"value": v, "alerts": n, "kept": (k, v) in kept}
                     for (k, v), n in sorted(everything.items(), key=lambda x: -x[1])]}
