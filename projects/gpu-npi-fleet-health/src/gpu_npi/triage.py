"""Detection to triage: one ticket per flagged GPU, and a post-mortem draft whose wording a model may write."""

from __future__ import annotations

import re
from typing import Any

from . import llm
from .qualify import OWNER, STEP

FLEET_OWNER = {"memory": "vendor RMA", "silicon_perf": "platform (drain and requalify)"}
FLEET_STEP = {
    "memory": "Cordon the GPU, drain jobs, return to vendor with the ECC history.",
    "silicon_perf": "Schedule a drain, rerun the burn-in against the baseline, then RMA or return to service.",
}
SEVERITY = {"failing": "high", "degraded": "medium", "watch": "low", "FAIL": "high", "RETEST": "medium",
            "REFLASH": "low"}


def lot_ticket(row: dict[str, Any], lot_name: str) -> dict[str, Any]:
    return {
        "source": f"burn-in {lot_name}", "id": row["id"], "class": row["class"],
        "severity": SEVERITY[row["disposition"]], "state": row["disposition"],
        "owner": OWNER[row["class"]], "next": STEP[row["class"]], "evidence": row["evidence"],
        "timeline": [f"burn-in finished for {row['id']} (rack {row['rack']}, slot {row['slot']})",
                     f"baseline comparison classed it {row['class'].replace('_', ' ')}",
                     f"disposition {row['disposition']}, owner {OWNER[row['class']]}"],
    }


def fleet_ticket(row: dict[str, Any]) -> dict[str, Any]:
    tl = []
    if row["first_flag_day"] is not None:
        tl.append(f"day {row['first_flag_day']}: first detector fired")
    if row["level_flag_day"] is not None and row["level_flag_day"] != row["first_flag_day"]:
        tl.append(f"day {row['level_flag_day']}: a fixed floor alone would first have fired")
    tl.append(f"day {len(row['tflops']) - 1}: state {row['state']}")
    return {"source": "fleet scan", "id": row["id"], "class": row["class"],
            "severity": SEVERITY[row["state"]], "state": row["state"],
            "owner": FLEET_OWNER[row["class"]], "next": FLEET_STEP[row["class"]],
            "evidence": row["evidence"], "timeline": tl}


def offline_summary(t: dict[str, Any]) -> str:
    return (f"{t['id']} was flagged {t['state']} ({t['class'].replace('_', ' ')}). "
            f"{t['evidence'][0]}. Next: {t['next']}")


def _complete_sentences(text: str) -> str:
    cut = max(text.rfind(c) for c in ".!?")
    return text[: cut + 1].strip() if cut >= 0 else ""


def _nums(text: str) -> set[str]:
    return set(re.findall(r"\d+(?:\.\d+)?", text))


def summarise(t: dict[str, Any], visitor: str) -> dict[str, str]:
    base = offline_summary(t)
    allowed = _nums(" ".join(t["evidence"] + t["timeline"] + [t["id"], t["next"]]))
    try:
        reply = _ask(t, visitor)
    except llm.LimitReached:
        return {"text": base, "source": "offline rules (model busy: try again in a minute)"}
    text = _complete_sentences(reply.text) if reply else ""
    word = t["class"].split("_")[0]
    if text and t["id"] in text and word in text.lower() and _nums(text) <= allowed:
        return {"text": text, "source": llm.source_label(reply)}
    return {"text": base, "source": llm.source_label(reply, used_fallback=reply is not None)}


def _ask(t: dict[str, Any], visitor: str) -> llm.Reply | None:
    return llm.chat(
        "You write the summary paragraph of a short post-mortem for an infrastructure team. "
        "One sentence of at most 25 words that names the GPU id, the cause class and the next step. "
        "Use only the facts given. Do not add numbers that are not given.",
        f"GPU {t['id']}, class {t['class']}, state {t['state']}, owner {t['owner']}\nEvidence:\n"
        + "\n".join(t["evidence"][:4]) + "\nTimeline:\n" + "\n".join(t["timeline"]),
        visitor, 60,
    )
