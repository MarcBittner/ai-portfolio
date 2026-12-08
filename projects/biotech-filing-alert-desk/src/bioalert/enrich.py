from __future__ import annotations

from . import llm


def add_note(rec: dict, use_model: bool, visitor: str = "") -> dict:
    """Attach an analyst note and, when no rule fits, a model-suggested event type that stays flagged for review."""
    out = {"note": None, "tier": "template", "label": "no model used", "suggested_type": None, "rejected": []}
    if use_model and llm.enabled():
        try:
            reply, tier, label = llm.call(llm.NOTE_SYSTEM, rec["text"][:900], 60, visitor)
            if llm.grounded(reply, rec["text"]):
                out.update(note=reply, tier=tier or "model", label=label)
            else:
                out["rejected"].append("note dropped: it used a number that is not in the source")
                out["label"] = label
            if rec["event"] == "other":
                reply, tier, label = llm.call(llm.TYPE_SYSTEM, rec["text"][:700], 6, visitor)
                t = llm.one_type(reply)
                if t:
                    out.update(suggested_type=t, type_tier=tier)
                else:
                    out["rejected"].append("type dropped: not in the event vocabulary")
        except Exception as exc:  # noqa: BLE001 - any gateway failure falls back to the template
            out["rejected"].append(f"gateway unavailable: {type(exc).__name__}")
    if not out["note"]:
        out["note"] = llm.template_note(rec)
    return out
