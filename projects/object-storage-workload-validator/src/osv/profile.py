"""Workload brief -> structured profile.

Numbers come only from the rule extractor. The model may propose the workload pattern and extra S3 features, and a
proposal is kept only if its quoted evidence appears in the brief.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field

PATTERNS = ["ai_training", "backup_recovery", "media_archive", "analytics", "app_data"]
FEATURES = ["multipart", "ranged_get", "versioning", "object_lock", "lifecycle", "presigned_urls", "kms_encryption", "replication",
            "event_notifications", "bulk_listing"]

PATTERN_WORDS = {
    "ai_training": ["checkpoint", "training", "gpu", "dataset", "model artifact", "agent runtime", "embedding"],
    "backup_recovery": ["backup", "restore", "recovery", "immutable", "retention", "archive tier", "ransomware"],
    "media_archive": ["media", "video", "footage", "renders", "assets", "transcode", "migrat"],
    "analytics": ["parquet", "lake", "spark", "analytics", "query engine", "warehouse"],
}
FEATURE_WORDS = {
    "multipart": ["multipart", "multi-part", "large object", "checkpoint", "gb each", "gb objects"],
    "ranged_get": ["range read", "ranged", "byte range", "partial read", "shard", "parquet"],
    "versioning": ["versioning", "versioned", "object versions"],
    "object_lock": ["object lock", "immutable", "worm", "legal hold", "ransomware"],
    "lifecycle": ["lifecycle", "expire", "expiry", "tier down", "age out"],
    "presigned_urls": ["presigned", "pre-signed", "signed url"],
    "kms_encryption": ["kms", "customer-managed key", "customer managed key", "sse-kms"],
    "replication": ["replicat", "second region", "cross-region"],
    "event_notifications": ["event notification", "bucket notification", "on upload trigger", "triggers a"],
    "bulk_listing": ["listing", "list every", "inventory", "per prefix", "million objects"],
}
MODEL_STEMS = {
    "multipart": ["multipart", "large file", "large object", "gb", "checkpoint"],
    "ranged_get": ["range", "seek", "partial", "slice", "shard"],
    "versioning": ["version", "revision", "history", "roll back", "rollback", "previous", "old copies"],
    "object_lock": ["immutab", "lock", "worm", "tamper", "cannot be deleted", "ransomware", "legal hold"],
    "lifecycle": ["expire", "expiry", "age out", "tier", "delete after", "older than", "lifecycle"],
    "presigned_urls": ["sign", "temporary link", "share link", "expiring link", "expiring url"],
    "kms_encryption": ["kms", "key", "encrypt", "cmk"],
    "replication": ["replic", "second region", "another region", "disaster", "mirror", "dr site"],
    "event_notifications": ["notif", "trigger", "on upload", "webhook", "event"],
    "bulk_listing": ["list", "inventory", "enumerat", "million objects"],
}
TOOLS = ["rclone", "boto3", "aws cli", "s3cmd", "veeam", "restic", "spark", "pytorch", "terraform", "minio client", "cyberduck"]
SOURCES = ["another s3-compatible store", "on-premises", "on prem", "aws s3", "ceph", "minio", "azure blob", "gcs"]

_UNIT_TB = {"pb": 1000.0, "tb": 1.0, "gb": 0.001, "p": 1000.0, "t": 1.0}
_UNIT_MB = {"tb": 1e6, "gb": 1e3, "mb": 1.0, "kb": 1e-3, "kib": 1e-3, "mib": 1.0, "gib": 1e3}


@dataclass
class Profile:
    pattern: str = "app_data"
    capacity_tb: float = 0.0
    avg_object_mb: float = 0.0
    peak_gbps: float = 0.0
    retention_days: int = 0
    restore_hours: int = 0
    restore_tb: float = 0.0
    growth_pct: int = 30
    migration: bool = False
    source: str = ""
    features: list[str] = field(default_factory=list)
    tools: list[str] = field(default_factory=list)
    evidence: dict[str, str] = field(default_factory=dict)

    def as_dict(self) -> dict:
        return asdict(self)


def _num(s: str) -> float:
    return float(s.replace(",", ""))


def _first(pattern: str, text: str, flags: int = re.I) -> re.Match | None:
    return re.search(pattern, text, flags)


def _find_pattern(text: str) -> str:
    low = text.lower()
    scores = {p: sum(w in low for w in ws) for p, ws in PATTERN_WORDS.items()}
    best = max(scores, key=lambda p: scores[p])
    return best if scores[best] else "app_data"


def extract(text: str) -> Profile:
    low = text.lower()
    p = Profile(pattern=_find_pattern(text))
    caps = [(_num(m.group(1)) * _UNIT_TB[m.group(2).lower()]) for m in re.finditer(r"(\d[\d,]*\.?\d*)\s*(pb|tb)\b(?!\s*/s)", text, re.I)]
    caps = [c for c in caps if c > 0]
    p.capacity_tb = max(caps) if caps else 0.0
    m = _first(r"(\d[\d,]*\.?\d*)\s*(mb|mib|gb|gib|kb|kib)\s*(?:each|per object|average|avg|objects|shards|files)", text)
    if m:
        p.avg_object_mb = _num(m.group(1)) * _UNIT_MB[m.group(2).lower()]
        p.evidence["avg_object_mb"] = m.group(0)
    m = _first(r"(\d[\d,]*\.?\d*)\s*(gb/s|gbps|gib/s)", text)
    if m:
        p.peak_gbps = round(_num(m.group(1)) * 8 if "/s" in m.group(2).lower() else _num(m.group(1)), 2)
        p.evidence["peak_gbps"] = m.group(0)
    m = _first(r"(\d+)[- ]day\s+retention|retention\s+(?:of\s+)?(\d+)\s+days", text)
    if m:
        p.retention_days = int(m.group(1) or m.group(2))
    m = _first(r"within\s+(\d+)\s+hours|in\s+(\d+)\s+hours|(\d+)\s+hour\s+restore", text)
    if m:
        p.restore_hours = int(next(g for g in m.groups() if g))
    m = _first(r"restor\w*\s+(?:of\s+)?(\d[\d,]*\.?\d*)\s*(pb|tb)", text)
    if m:
        p.restore_tb = _num(m.group(1)) * _UNIT_TB[m.group(2).lower()]
    m = _first(r"(\d+)\s*%\s*(?:a year|per year|yearly|annual)", text)
    if m:
        p.growth_pct = int(m.group(1))
    p.migration = any(w in low for w in ("migrat", "move from", "moving from", "cutover", "cut over"))
    for s in SOURCES:
        if s in low and p.migration:
            p.source = s
            break
    p.tools = [t for t in TOOLS if t in low]
    for f, words in FEATURE_WORDS.items():
        hit = next((w for w in words if w in low), None)
        if hit:
            p.features.append(f)
            p.evidence[f] = _quote(text, hit)
    if p.capacity_tb:
        p.evidence["capacity_tb"] = next(m.group(0) for m in re.finditer(r"(\d[\d,]*\.?\d*)\s*(pb|tb)\b", text, re.I)
                                         if _num(m.group(1)) * _UNIT_TB[m.group(2).lower()] == p.capacity_tb)
    return p


def _quote(text: str, word: str) -> str:
    i = text.lower().index(word)
    a = max(text.rfind(". ", 0, i) + 2, 0) if text.rfind(". ", 0, i) != -1 else 0
    z = text.find(". ", i)
    sent = text[a:z if z != -1 else len(text)].strip(" ,.;")
    return sent if len(sent) <= 150 else sent[max(0, i - a - 60):i - a + len(word) + 60].strip(" ,.;")


def merge_model(base: Profile, proposal: dict | None, text: str) -> tuple[Profile, list[dict]]:
    """Fold a model proposal into the rule profile; return what was accepted or rejected and why."""
    notes: list[dict] = []
    if not isinstance(proposal, dict):
        return base, notes
    low = text.lower()
    pat = proposal.get("pattern")
    if pat in PATTERNS and pat != base.pattern:
        notes.append({"field": "pattern", "value": pat, "accepted": False,
                      "why": f"rules read the brief as {base.pattern}; a differing pattern is shown, not applied"})
    for item in proposal.get("features") or []:
        if not isinstance(item, dict):
            continue
        name, quote = item.get("name"), str(item.get("quote", "")).strip()
        if name not in FEATURES:
            notes.append({"field": str(name), "value": quote, "accepted": False, "why": "not a known S3 feature"})
        elif name in base.features:
            continue
        elif len(quote) < 4 or quote.lower() not in low:
            notes.append({"field": name, "value": quote, "accepted": False, "why": "quoted evidence is not in the brief"})
        elif not any(w in quote.lower() for w in MODEL_STEMS[name]):
            notes.append({"field": name, "value": quote, "accepted": False, "why": "the quote is in the brief but says nothing about this feature"})
        else:
            base.features.append(name)
            base.evidence[name] = quote
            notes.append({"field": name, "value": quote, "accepted": True, "why": "found by the model; quote is in the brief and speaks to the feature"})
    return base, notes
