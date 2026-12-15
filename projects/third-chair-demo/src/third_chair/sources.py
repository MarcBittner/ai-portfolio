from __future__ import annotations

import difflib

FIELDS = {
    "clipstream": {"id": "post_id", "author": "account", "desc": "text", "sound": "audio_title", "ts": "posted_at"},
    "adshelf": {"ad_id": "post_id", "page_name": "account", "creative_text": "text", "audio": "audio_title",
                "start_time": "posted_at"},
    "vendorpulse": {"uid": "post_id", "handle": "account", "text": "text", "music": "audio_title", "created": "posted_at"},
}
DRIFT = {"clipstream": ("desc", "description"), "adshelf": ("creative_text", "body"),
         "vendorpulse": ("music", "track_name")}
SYNONYMS = {"text": {"description", "body", "caption", "content"}, "audio_title": {"track_name", "sound_name", "song"}}


class SchemaDrift(Exception):
    def __init__(self, missing: list[str]):
        super().__init__("schema drift: missing " + ", ".join(missing))
        self.missing = missing


def to_raw(src: str, p: dict) -> dict:
    if src == "clipstream":
        return {"id": p["post_id"], "author": p["account"], "desc": p["text"], "sound": p["audio_title"],
                "ts": p["posted_at"], "link": p["cta"], "paid_partnership": p["paid"], "views": p["impressions"]}
    if src == "adshelf":
        return {"ad_id": p["post_id"], "page_name": p["account"], "creative_text": p["text"], "audio": p["audio_title"],
                "start_time": p["posted_at"], "landing_url": p["cta"], "impressions_low": int(p["impressions"] * 0.8),
                "impressions_high": int(p["impressions"] * 1.2)}
    return {"uid": p["post_id"], "handle": p["account"], "text": p["text"], "music": p["audio_title"],
            "created": p["posted_at"], "cta": p["cta"], "sponsored": p["paid"], "reach": p["impressions"]}


def drift(src: str, raw: dict) -> dict:
    old, new = DRIFT[src]
    out = dict(raw)
    out[new] = out.pop(old)
    return out


def normalise(src: str, raw: dict, aliases: dict[str, str] | None = None) -> dict:
    aliases = aliases or {}
    out: dict = {}
    missing = []
    for key, canon in FIELDS[src].items():
        k = key if key in raw else aliases.get(key, key)
        if k in raw:
            out[canon] = raw[k]
        else:
            missing.append(key)
    if missing:
        raise SchemaDrift(missing)
    if src == "clipstream":
        out.update(cta=raw.get("link", ""), paid=bool(raw.get("paid_partnership")), impressions=raw.get("views", 0))
    elif src == "adshelf":
        out.update(cta=raw.get("landing_url", ""), paid=False,
                   impressions=(raw.get("impressions_low", 0) + raw.get("impressions_high", 0)) // 2)
    else:
        out.update(cta=raw.get("cta", ""), paid=bool(raw.get("sponsored")), impressions=raw.get("reach", 0))
    return out


def propose_mapping(src: str, payloads: list[dict]) -> dict:
    """Propose {expected_key: actual_key}; accepted only if every payload then normalises cleanly."""
    expected = set(FIELDS[src]) | {"link", "paid_partnership", "views", "landing_url", "impressions_low",
                                   "impressions_high", "cta", "sponsored", "reach"}
    proposal: dict[str, str] = {}
    checks = []
    for exp in FIELDS[src]:
        if all(exp in p for p in payloads):
            continue
        extras = sorted({k for p in payloads for k in p if k not in expected})
        canon = FIELDS[src][exp]
        pool = SYNONYMS.get(canon, set()) | set(extras)
        best = max(extras, key=lambda c: (c in SYNONYMS.get(canon, ()), difflib.SequenceMatcher(None, exp, c).ratio()),
                   default=None)
        if best is None or best not in pool:
            checks.append({"field": exp, "candidate": None, "ok": False})
            continue
        proposal[exp] = best
        checks.append({"field": exp, "candidate": best, "ok": True})
    verified = bool(proposal) and all(_clean(src, p, proposal) for p in payloads)
    return {"mapping": proposal if verified else {}, "verified": verified, "checks": checks}


def _clean(src: str, payload: dict, aliases: dict) -> bool:
    try:
        n = normalise(src, payload, aliases)
    except SchemaDrift:
        return False
    return all(isinstance(n[c], str) and n[c] for c in ("post_id", "account", "text", "audio_title"))
