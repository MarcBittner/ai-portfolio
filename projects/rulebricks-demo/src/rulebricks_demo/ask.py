"""Ask box: turn a plain-English request into one proposed row, then validate it with code.

The default parser is a rules engine (no model). With use_model and LLM_GATEWAY_URL set, a
model proposes the same structure instead. Either way the proposal goes through validate(),
which decides: nothing a model says is applied without passing the table check.
"""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from typing import Any

from pydantic import BaseModel, Field

from rulebricks_demo.engine import DOMAINS, PROMOS, REGIONS, TIERS, Row, analyze

RULES_LABEL = "Rules engine (no model)"
MODEL_LABEL = "Model proposes, code validates"
GATEWAY_TIMEOUT = 8


class Proposal(BaseModel):
    tier: list[str] = Field(default_factory=lambda: list(TIERS))
    region: list[str] = Field(default_factory=lambda: list(REGIONS))
    promo: list[str] = Field(default_factory=lambda: list(PROMOS))
    total_min: float = 0
    total_max: float | None = None
    discount: int
    approval: bool | None = None


class AskError(ValueError):
    pass


_NUM = r"\$?\s*([\d,]+(?:\.\d+)?)"


def _money(s: str) -> float:
    return float(s.replace(",", ""))


def parse_rules(text: str) -> Proposal:
    t = text.lower()
    pct = re.search(r"(\d+(?:\.\d+)?)\s*(?:%|percent)", t)
    if not pct:
        raise AskError("No discount percent found. Try: give gold customers 12% over $1,000.")
    tiers = [x for x in TIERS if re.search(rf"\b{x}\b", t)]
    regions = [x for x in REGIONS if re.search(rf"\b{x}\b", t)]
    if re.search(r"\binternational\b", t) and "intl" not in regions:
        regions.append("intl")
    promos: list[str] = []
    if re.search(r"spring", t):
        promos.append("SPRING10")
    if re.search(r"\bvip\b", t):
        promos.append("VIP")
    if re.search(r"no (?:promo|code)|without a code", t):
        promos.append("none")
    lo = re.search(rf"(?:over|above|at least|more than|from)\s*{_NUM}", t)
    hi = re.search(rf"(?:under|below|less than|up to)\s*{_NUM}", t)
    approval: bool | None = None
    if re.search(r"no approval|without approval", t):
        approval = False
    elif re.search(r"(?:needs?|requires?|with|and) (?:manager )?approval", t):
        approval = True
    return Proposal(
        tier=tiers or list(TIERS),
        region=regions or list(REGIONS),
        promo=promos or list(PROMOS),
        total_min=_money(lo.group(1)) if lo else 0,
        total_max=_money(hi.group(1)) if hi else None,
        discount=round(float(pct.group(1))),
        approval=approval,
    )


def _gateway_chat(system: str, prompt: str) -> str:
    url = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
    if not url:
        raise AskError("No model gateway is configured here; use the rules engine.")
    req = urllib.request.Request(
        url + "/v1/chat/completions",
        data=json.dumps(
            {
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": prompt},
                ],
                "max_tokens": 200,
            }
        ).encode(),
        headers={"content-type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=GATEWAY_TIMEOUT) as r:
            return json.loads(r.read())["choices"][0]["message"]["content"]
    except (urllib.error.URLError, TimeoutError, KeyError, ValueError) as exc:
        raise AskError("The model did not answer in time; use the rules engine.") from exc


MODEL_SYSTEM = (
    "Convert the request into one JSON object with keys tier (list from bronze, silver, gold, "
    "platinum), region (list from west, east, central, intl), promo (list from none, SPRING10, "
    "VIP), total_min (number), total_max (number or null), discount (integer percent), approval "
    "(true, false or null). Omit a key or use the full list when the request does not restrict "
    "it. Reply with JSON only."
)


def parse_model(text: str) -> Proposal:
    raw = _gateway_chat(MODEL_SYSTEM, text)
    m = re.search(r"\{.*\}", raw, re.S)
    if not m:
        raise AskError("The model reply was not a row proposal.")
    try:
        data = json.loads(m.group(0))
        clean: dict[str, Any] = {}
        for k in ("tier", "region", "promo"):
            vals = [v for v in data.get(k, []) if v in DOMAINS[k]]
            if vals:
                clean[k] = vals
        clean["total_min"] = max(0.0, float(data.get("total_min") or 0))
        clean["total_max"] = float(data["total_max"]) if data.get("total_max") else None
        clean["discount"] = round(float(data["discount"]))
        clean["approval"] = data.get("approval") if isinstance(data.get("approval"), bool) else None
        return Proposal(**clean)
    except (ValueError, KeyError, TypeError) as exc:
        raise AskError("The model reply was not a valid row proposal.") from exc


Region = dict[str, Any]
INF = float("inf")


def _region(r: Row | Proposal) -> Region:
    return {
        "tier": set(r.tier),
        "region": set(r.region),
        "promo": set(r.promo),
        "lo": float(r.total_min),
        "hi": INF if r.total_max is None else float(r.total_max),
    }


def _intersects(a: Region, b: Region) -> bool:
    return (
        bool(a["tier"] & b["tier"])
        and bool(a["region"] & b["region"])
        and bool(a["promo"] & b["promo"])
        and max(a["lo"], b["lo"]) < min(a["hi"], b["hi"])
    )


def _inside(p: Region, h: Region) -> bool:
    return (
        p["tier"] <= h["tier"]
        and p["region"] <= h["region"]
        and p["promo"] <= h["promo"]
        and p["lo"] >= h["lo"]
        and p["hi"] <= h["hi"]
    )


def _subtract(h: Region, p: Region) -> list[Region]:
    pieces: list[Region] = []
    cur = {k: (set(v) if isinstance(v, set) else v) for k, v in h.items()}
    for d in ("tier", "region", "promo"):
        out = cur[d] - p[d]
        if out:
            pieces.append({**cur, d: out})
            cur[d] = cur[d] & p[d]
    if p["lo"] > cur["lo"]:
        pieces.append({**cur, "hi": p["lo"]})
    if p["hi"] < cur["hi"]:
        pieces.append({**cur, "lo": p["hi"]})
    return pieces


def _money_text(v: float) -> str:
    return f"${v:,.0f}"


def _name(reg: Region) -> str:
    parts = []
    for d, domain in DOMAINS.items():
        vals = [x for x in domain if x in reg[d]]
        if len(vals) != len(domain):
            parts.append("/".join(v.capitalize() if d != "promo" else v for v in vals))
    if reg["lo"] > 0 and reg["hi"] < INF:
        parts.append(f"{_money_text(reg['lo'])} to {_money_text(reg['hi'])}")
    elif reg["lo"] > 0:
        parts.append(f"{_money_text(reg['lo'])} and over")
    elif reg["hi"] < INF:
        parts.append(f"under {_money_text(reg['hi'])}")
    return ", ".join(parts) or "Any order"


def _row(reg: Region, rid: str, base: Row, name: str | None = None, **over: Any) -> Row:
    data = base.model_dump()
    data.update(
        id=rid,
        name=name or _name(reg),
        tier=[x for x in TIERS if x in reg["tier"]],
        region=[x for x in REGIONS if x in reg["region"]],
        promo=[x for x in PROMOS if x in reg["promo"]],
        total_min=reg["lo"],
        total_max=None if reg["hi"] == INF else reg["hi"],
    )
    data.update(over)
    return Row(**data)


def _plain(rows: list[int]) -> str:
    return " and ".join(f"row {n}" for n in rows) if len(rows) < 3 else (
        ", ".join(f"row {n}" for n in rows[:-1]) + f" and row {rows[-1]}"
    )


def validate(rows: list[Row], p: Proposal, next_row: int) -> dict[str, Any]:
    used = 0

    def new_id() -> str:
        nonlocal used
        rid = f"r{next_row + used:02d}"
        used += 1
        return rid

    if not 0 <= p.discount <= 50:
        return {"ok": False, "kind": "invalid", "message": "Discount must be between 0 and 50 percent."}
    if p.total_max is not None and p.total_max <= p.total_min:
        return {"ok": False, "kind": "invalid", "message": "The upper total must be above the lower total."}
    try:
        reg = _region(Row(id="p", name="p", **p.model_dump(exclude={"approval"}), approval=bool(p.approval)))
    except ValueError as exc:
        return {"ok": False, "kind": "invalid", "message": str(exc)}
    hits = [(n, r) for n, r in enumerate(rows, 1) if _intersects(reg, _region(r))]
    base_issues = analyze(rows)["issue_cells"]
    nums = [n for n, _ in hits]
    if not hits:
        row = _row(reg, new_id(), Row(id="x", name="x", tier=list(TIERS), region=list(REGIONS), promo=list(PROMOS), discount=p.discount), approval=bool(p.approval))
        cand = [*rows, row]
        kind, replaced = "new", []
    elif len(hits) == 1:
        n, host = hits[0]
        host_reg = _region(host)
        appr = host.approval if p.approval is None else p.approval
        if reg == host_reg:
            row = host.model_copy(update={"discount": p.discount, "approval": appr})
            cand = [*rows[: n - 1], row, *rows[n:]]
            kind, replaced = "replace", [n]
        elif _inside(reg, host_reg):
            prow = _row(reg, new_id(), host, discount=p.discount, approval=appr)
            rest = [
                _row(piece, new_id(), host)
                for piece in _subtract(host_reg, reg)
            ]
            cand = [*rows[: n - 1], *rest, prow, *rows[n:]]
            kind, replaced = "carve", [n]
        else:
            return _reject(nums, rows, "The request spills outside it.")
    else:
        return _reject(nums, rows, "")
    after = analyze(cand)
    if after["issue_cells"] > base_issues:
        return {
            "ok": False,
            "kind": "overlap" if after["overlaps"] else "gap",
            "overlap_rows": nums,
            "message": "Applying this would leave the table with an overlap or a gap.",
        }
    return {
        "ok": True,
        "kind": kind,
        "replaces_rows": replaced,
        "message": {
            "new": "Fills a part of the order space no row covers. No overlap, no gap.",
            "replace": f"Same conditions as row {replaced[0] if replaced else ''}: changes its outcome only. No overlap, no gap.",
            "carve": f"Sits inside row {replaced[0] if replaced else ''}; that row is split so the rest keeps its outcome. No overlap, no gap.",
        }[kind],
        "rows_after": len(cand),
        "ids_used": used,
        "_rows": cand,
    }


def _reject(nums: list[int], rows: list[Row], extra: str) -> dict[str, Any]:
    names = "; ".join(f"row {n} ({rows[n - 1].name}, {rows[n - 1].discount}%)" for n in nums)
    return {
        "ok": False,
        "kind": "overlap",
        "overlap_rows": nums,
        "message": f"Overlaps {_plain(nums)}: {names}. {extra}".strip(),
    }
