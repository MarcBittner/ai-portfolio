"""Plain-language description to validated spec: keyword reader first, model fills the rest."""

from __future__ import annotations

from . import llm
from .spec import keywords, parse_model_json, validate


def read(text: str, use_model: bool, visitor: str = "") -> dict:
    found = keywords(text)
    sources = {k: "keywords" for k in found}
    tier, label, note = "offline", "keyword reader only", ""
    merged = dict(found)
    if use_model and llm.enabled():
        try:
            reply, tier, label = llm.intake(text, visitor)
        except Exception as exc:  # any gateway failure leaves the keyword reading
            note = f"model unreachable ({type(exc).__name__}); keyword reader only"
        else:
            model = {} if tier == "offline" else parse_model_json(reply)
            if not model:
                note = "model returned no usable JSON; keyword reader only"
            for key, value in model.items():
                # A number the keyword reader found in the text outranks the model's reading of it.
                if key not in merged and _supported(key, value, text):
                    merged[key] = value
                    sources[key] = "model"
    spec, notes = validate(merged)
    sources = {k: v for k, v in sources.items() if str(spec.public().get(k, "")).lower() == str(merged.get(k, "")).lower()
               or k == "name"}
    return {"spec": spec.public(), "sources": sources, "notes": notes, "tier": tier, "label": label, "model_note": note}


def _supported(key: str, value, text: str) -> bool:
    """Numbers must appear in the description; the model may not invent capacity."""
    if key in ("min_size", "max_size", "data_gb", "port"):
        return str(value) in text
    return True
