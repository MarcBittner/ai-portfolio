"""The cluster spec, the rule-based reader of a plain-English request, and the merge with a model's proposal."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass

CLOUDS = ("aws", "gcp", "azure")
REGIONS = {
    "aws": {"us": "us-east-1", "eu": "eu-west-1", "ap": "ap-southeast-1"},
    "gcp": {"us": "us-central1", "eu": "europe-west1", "ap": "asia-southeast1"},
    "azure": {"us": "eastus2", "eu": "westeurope", "ap": "southeastasia"},
}
ENVS = ("dev", "staging", "prod")
EXPOSURES = ("private", "public")
LIMITS = {"shards": (1, 12), "replicas": (1, 5), "memory_gb": (8, 256), "disk_gb": (100, 16000), "peak_qps": (10, 50000), "retention_days": (1, 1095)}


@dataclass
class Spec:
    team: str = "unnamed-team"
    cloud: str = "aws"
    area: str = "us"
    env: str = "dev"
    shards: int = 1
    replicas: int = 1
    memory_gb: int = 32
    disk_gb: int = 500
    peak_qps: int = 200
    retention_days: int = 30
    exposure: str = "private"

    @property
    def region(self) -> str:
        return REGIONS[self.cloud][self.area]

    @property
    def name(self) -> str:
        return f"{self.team}-{self.env}"

    def to_dict(self) -> dict:
        return {**asdict(self), "region": self.region, "name": self.name}


DEFAULTS = asdict(Spec())
_WORD_NUM = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6}


def _num(text: str) -> int:
    if text in _WORD_NUM:
        return _WORD_NUM[text]
    mult = 1000 if text.endswith("k") else 1
    return int(float(text.rstrip("k").replace(",", "")) * mult)


_N = r"(\d[\d,]*(?:\.\d+)?k?|one|two|three|four|five|six)"


def read_request(text: str) -> dict:
    """Only fields the text states; everything else is left to the model or the defaults."""
    t = text.lower()
    out: dict = {}
    if m := re.search(r"team[ -]([a-z][a-z0-9-]{1,20})", t) or re.search(r"\b(?:for|the) ([a-z][a-z0-9-]{1,20}) (?:team|folks)\b", t):
        out["team"] = m.group(1).strip("-")
    for cloud, pat in (("gcp", r"\b(gcp|google|gke)\b"), ("azure", r"\b(azure|aks)\b"), ("aws", r"\b(aws|eks|amazon)\b")):
        if re.search(pat, t):
            out["cloud"] = cloud
            break
    for area, pat in (("eu", r"\b(eu|europe|european|frankfurt|ireland)\b"), ("ap", r"\b(apac|asia|singapore)\b"), ("us", r"\b(us|usa|virginia|america)\b(?!\w)")):
        if re.search(pat, t) and not (area == "us" and re.search(r"\b(give|tell|send) us\b", t)):
            out["area"] = area
            break
    if re.search(r"\b(prod|production|customer[- ]facing)\b", t):
        out["env"] = "prod"
    elif re.search(r"\bstaging\b", t):
        out["env"] = "staging"
    elif re.search(r"\b(dev|sandbox|prototype|experiment)\b", t):
        out["env"] = "dev"
    for field, pat in (
        ("shards", _N + r"[ -]shards?\b"),
        ("replicas", _N + r"[ -](?:replicas?|copies)\b"),
        ("memory_gb", _N + r"\s?gb (?:of )?(?:ram|memory)"),
        ("disk_gb", _N + r"\s?gb (?:of )?(?:disk|storage|ssd)"),
        ("peak_qps", _N + r"\s?(?:qps|queries (?:per|a) second)"),
        ("retention_days", _N + r"[ -]days?\b"),
    ):
        if m := re.search(pat, t):
            out[field] = _num(m.group(1))
    if m := re.search(_N + r"\s?tb (?:of )?(?:disk|storage|ssd|data)", t):
        out["disk_gb"] = _num(m.group(1)) * 1000
    if re.search(r"\b(?:not|no|never|don't)\b[^.;,]{0,25}\b(?:public|internet|expose)", t):
        out["exposure"] = "private"
    elif re.search(r"\b(public(ly)?|internet[- ]facing|open to the (internet|world)|from anywhere)\b", t):
        out["exposure"] = "public"
    elif re.search(r"\b(private|internal only|no public)\b", t):
        out["exposure"] = "private"
    return out


def _valid(field: str, value: object) -> object | None:
    if field in LIMITS:
        if isinstance(value, bool) or not isinstance(value, (int, float, str)):
            return None
        try:
            n = int(float(str(value).replace(",", "")))
        except (ValueError, OverflowError):
            return None
        lo, hi = LIMITS[field]
        return n if lo <= n <= hi else None
    if not isinstance(value, str):
        return None
    v = value.strip().lower()
    allowed = {"cloud": CLOUDS, "area": ("us", "eu", "ap"), "env": ENVS, "exposure": EXPOSURES}.get(field)
    if allowed:
        return v if v in allowed else None
    return v if re.fullmatch(r"[a-z][a-z0-9-]{1,20}", v) else None


def merge(stated: dict, proposed: dict) -> tuple[Spec, list[dict]]:
    """What the text states wins over the model; the model may fill gaps but never open a cluster to the internet."""
    values, rows = dict(DEFAULTS), []
    for field, default in DEFAULTS.items():
        said = _valid(field, stated[field]) if field in stated else None
        model = _valid(field, proposed[field]) if field in proposed else None
        if field in stated and said is None:
            rows.append({"field": field, "value": default, "source": "default", "note": f"asked for {stated[field]}, outside platform limits"})
            continue
        if said is not None:
            note = f"model suggested {model}" if model is not None and model != said else ""
            value, source = said, "request"
        elif model is not None and model != default and not (field == "exposure" and model == "public"):
            value, source, note = model, "model", "not stated in the request: confirm"
        else:
            value, source, note = default, "default", ""
            if field == "exposure" and model == "public":
                note = "model suggested public; ignored"
        values[field] = value
        rows.append({"field": field, "value": value, "source": source, "note": note})
    return Spec(**values), rows
