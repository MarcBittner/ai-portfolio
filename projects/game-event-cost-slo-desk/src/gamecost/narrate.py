"""Roadmap note for an approved change. The model writes it; code keeps it only if every number in
it is one the replay produced. Otherwise a template note is used and the page says why."""

from __future__ import annotations

import re

from gamecost import llm
from gamecost.pipelines import Pipeline

SYSTEM = ("You write one short paragraph (at most 3 sentences) for an engineering roadmap. Plain "
          "words, no headings, no lists. Use only the numbers you are given, written the same way.")
NUM = re.compile(r"\d+(?:[.,]\d+)*")


def facts(p: Pipeline, cur: dict, pick: dict) -> dict:
    saving = round(100 * (1 - pick["dollars_day"] / cur["dollars_day"]), 1)
    return {
        "pipeline": p.name,
        "dollars_day_now": cur["dollars_day"], "dollars_day_new": pick["dollars_day"],
        "per_million_now": cur["per_million"], "per_million_new": pick["per_million"],
        "saving_pct": saving,
        "dollars_year_saved": round((cur["dollars_day"] - pick["dollars_day"]) * 365),
        "freshness_p95_new": pick["freshness_p95_min"], "freshness_slo": p.freshness_slo_min,
        "setting_new": pick["label"],
    }


def _allowed(f: dict) -> set[str]:
    out = set()
    for v in f.values():
        for n in NUM.findall(str(v)):
            out.add(n.replace(",", ""))
            if "." in n:
                out.add(n.rstrip("0").rstrip("."))
    out.update({"24", "1", "2", "3", "95"})
    return out


def check(text: str, f: dict) -> list[str]:
    allowed = _allowed(f)
    return [n for n in NUM.findall(text) if n.replace(",", "") not in allowed]


def template(f: dict) -> str:
    return (f"{f['pipeline']}: move to {f['setting_new']}. Replayed over a day that includes the "
            f"live-ops peak, cost falls from ${f['dollars_day_now']} to ${f['dollars_day_new']} a "
            f"day ({f['saving_pct']}% less, about ${f['dollars_year_saved']:,} a year) and "
            f"freshness p95 stays at {f['freshness_p95_new']} min against a "
            f"{f['freshness_slo']:g} min SLO.")


def note(p: Pipeline, cur: dict, pick: dict, visitor: str = "") -> dict:
    f = facts(p, cur, pick)
    try:
        ans = llm.chat(SYSTEM, f"Facts: {f}", visitor=visitor, max_tokens=140)
    except llm.GatewayUnavailable as exc:
        return {"text": template(f), "source": "template",
                "label": f"No usable model answer ({exc}); template note."}
    tier = f"{ans['tier']}: {ans['label'] or ans['model']}"
    bad = check(ans["text"], f)
    if bad:
        return {"text": template(f), "source": "template", "rejected": ans["text"],
                "label": f"The model ({tier}) used numbers the replay did not produce "
                         f"({', '.join(bad[:4])}); template note shown instead."}
    return {"text": ans["text"].strip(), "source": "model",
            "label": f"Written by the model ({tier}); every number checked against the replay."}
