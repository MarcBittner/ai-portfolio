"""Intake review: deterministic rules plus a text check on the free-text note. Code produces
every flag and the recommendation; a model may add text findings."""

from __future__ import annotations

from typing import Any

from . import data, rules, text


def text_flags(i: dict[str, Any], claims: dict[str, Any]) -> list[dict[str, Any]]:
    spec = data.SPECS[i["sku"]]
    out: list[dict[str, Any]] = []
    s = claims["serial"]
    if s and s != i["serial"]:
        out.append(rules.flag("text_serial_mismatch", f"notes say {s}, serial field says {i['serial']}",
                              [f'note: "{s}"', f"field: {i['serial']}"], "text"))
    w = claims["weight_g"]
    if w and abs(w - spec["weight_g"]) / spec["weight_g"] > 0.05:
        out.append(rules.flag("text_weight_mismatch",
                              f"notes say {w:g} g, the product is {spec['weight_g']:g} g",
                              [f"note weight: {w:g} g"], "text"))
    g = claims["grade"]
    if i.get("grade") is not None and g is not None and g != i["grade"]:
        out.append(rules.flag("text_grade_mismatch", f"notes say grade {g}, grade field says {i['grade']}",
                              [f"note: grade {g}", f"field: {i['grade']}"], "text"))
    for kind in text.TYPES:
        hits = [c for c in claims["concerns"] if c["type"] == kind]
        if not hits:
            continue
        srcs = {c["source"] for c in hits}
        src = "rules + model" if len(srcs) > 1 else ("model" if srcs == {"model"} else "text rules")
        out.append(rules.flag(f"text_{kind}", "; ".join(f'"{c["quote"]}"' for c in hits),
                              [f'"{c["quote"]}" ({c["source"]})' for c in hits], src))
    return out


def verdict(flags: list[dict[str, Any]]) -> str:
    sev = {f["severity"] for f in flags}
    return "blocked" if "block" in sev else "hold" if "hold" in sev else "review" if "warn" in sev else "verify"


def facts(i: dict[str, Any], flags: list[dict[str, Any]], rec: str) -> str:
    if not flags:
        return f"{i['id']}: no findings. Recommend verify and store."
    items = "; ".join(f"{f['title']} ({f['detail']})" for f in flags)
    return f"{i['id']}: {len(flags)} finding(s). {items}. Recommend {rec}."


def run(i: dict[str, Any], kyc: str, vault_serials: set[str], use_llm: bool = False,
        visitor: str = "") -> dict[str, Any]:
    claims, source, answered = text.read(i["note"], use_llm, visitor)
    flags = rules.check(i, kyc, vault_serials) + text_flags(i, claims)
    rec = verdict(flags)
    fx = facts(i, flags, rec)
    return {"intake_id": i["id"], "recommendation": rec, "flags": flags, "claims": claims,
            "reader": {"source": source, "model_answered": answered}, "summary": {"text": fx, "source": "computed from the findings"}}
