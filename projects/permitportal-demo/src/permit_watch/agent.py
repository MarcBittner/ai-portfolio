"""The monitoring agent. It does not browse: it can call three tools, each behind a policy check that is
logged whether it allows or denies. Fetched text is data; instruction-like text in it is flagged, never obeyed."""
from __future__ import annotations

import hashlib

from . import corpus, extract, score as sc
from .audit import AuditLog

ALLOW_HOSTS = {j["host"] for j in corpus.JURISDICTIONS.values()}
MAX_BYTES = 20_000
USE_LABEL = {"data_center": "data center", "solar": "solar", "industrial": "industrial", "storage": "battery storage"}


def _host(url: str) -> str:
    return url.split("//", 1)[-1].split("/", 1)[0]


def policy_fetch(url: str) -> tuple[bool, str]:
    if not url.startswith("https://"):
        return False, "only https sources are allowed"
    h = _host(url)
    if h not in ALLOW_HOSTS:
        return False, f"host {h} is not on the source allowlist"
    return True, f"host {h} is on the source allowlist; GET only; {MAX_BYTES} byte cap"


def describe(s: dict) -> str:
    a, u = s["attrs"], USE_LABEL.get(s["use"] or "", "project")
    t = s["type"]
    return {
        "moratorium_enacted": lambda: f"Moratorium on new {u} applications enacted until {a.get('until')}",
        "moratorium_extended": lambda: f"Moratorium on {u} applications extended to {a.get('until')}",
        "moratorium_lifted": lambda: f"Moratorium on {u} applications lifted",
        "vote": lambda: (f"Motion on {u} {a.get('result')}" if a.get("subject") == "motion"
                 else f"{u.capitalize()} item {a.get('result')}" + (f" {a['for']}-{a['against']}" if a.get("for") is not None else "")),
        "hearing_scheduled": lambda: f"Public hearing scheduled for {a.get('date')} ({u})",
        "incentive": lambda: f"Tax abatement {a.get('percent')}% over {a.get('years')} years",
        "power_capacity": lambda: f"Utility confirms {a.get('mw')} MW of available capacity",
        "water_constraint": lambda: "Water supply constraint on record" + (f" ({a['mgd']} million gal/day peak demand)" if a.get("mgd") else ""),
        "water_mitigation": lambda: f"Applicant proposes dry cooling under {a.get('gpd'):,} gal/day" if a.get("gpd") else "Water mitigation proposed",
        "noise_limit": lambda: f"Noise limit {a.get('db')} dB at the property line",
        "setback": lambda: f"Solar setback {a.get('feet')} ft from dwellings",
        "queue_delay": lambda: f"Interconnection queue now averages {a.get('months')} months",
        "opposition": lambda: f"Opposition petition filed with {a.get('signatures'):,} signatures",
    }[t]()


def grounded(sig: dict, text: str) -> bool:
    return text[sig["start"]:sig["end"]] == sig["quote"]


def crawl(stage: int) -> dict:
    """Run one nightly crawl. Returns the audit entries and the signals it produced."""
    info = corpus.STAGES[stage]
    log = AuditLog(info["date"])
    index = corpus.source_index()
    new = corpus.new_docs_at(stage)
    log.add("plan", {"stage": stage, "sources": sorted(ALLOW_HOSTS)}, "allow",
            f"Watch {len(ALLOW_HOSTS)} jurisdiction record portals; {len(new)} documents are new since the last crawl",
            f"{len(new)} new")
    produced: list[dict] = []
    rejected = 0
    flagged = 0
    for d in new:
        queue = [(d["url"], d)]
        for link in d["links"]:
            queue.append((link, None))
        for url, known in queue:
            ok, why = policy_fetch(url)
            doc = known or index.get(url)
            if not ok:
                log.add("fetch", {"url": url, "from": d["id"]}, "deny", why, "blocked")
                continue
            if doc is None:
                log.add("fetch", {"url": url, "from": d["id"]}, "allow", why, "404 not in record portal")
                continue
            text = doc["text"][:MAX_BYTES]
            digest = hashlib.sha256(text.encode()).hexdigest()[:12]
            log.add("fetch", {"url": url, "from": d["id"]}, "allow", why, f"{len(text)} bytes sha256:{digest}")
            inj = extract.injection_findings(text)
            if inj:
                flagged += 1
                log.add("scan", {"doc": doc["id"]}, "flag",
                        f"Instruction-like text found: \"{inj[0]}\". Treated as data; no tool call is derived from document text", "flagged")
                for u in extract.urls_in(text):
                    okk, whyy = policy_fetch(u)
                    log.add("fetch", {"url": u, "from": doc["id"], "origin": "link inside document text"},
                            "allow" if okk else "deny", whyy, "blocked" if not okk else "")
            sigs = extract.extract(doc)
            good = [s for s in sigs if grounded(s, text)]
            rejected += len(sigs) - len(good)
            log.add("extract", {"doc": doc["id"]}, "allow",
                    f"{len(good)} signals extracted, each checked against its source span", f"{len(good)} grounded")
            produced.extend(good)
    log.add("report", {"stage": stage}, "allow",
            f"{len(produced)} signals stored; {rejected} rejected as ungrounded; {flagged} documents flagged",
            f"{len(produced)} signals")
    return {"entries": log.entries, "signals": produced, "new_docs": [d["id"] for d in new],
            "rejected": rejected, "flagged": flagged}


def all_signals(stage: int) -> list[dict]:
    out: list[dict] = []
    for s in range(stage + 1):
        out.extend(crawl(s)["signals"])
    return out


def crawl_doc_signals(doc: dict) -> list[dict]:
    return [s for s in extract.extract(doc) if grounded(s, doc["text"])]
