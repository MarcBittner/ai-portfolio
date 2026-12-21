import re

from .forms import COUNTRY_ALIASES, PROFILE, SYNONYMS

AUTOCOMPLETE = {"email": "email", "tel": "phone", "given-name": "first_name",
                "family-name": "last_name", "name": "full_name", "url": "website"}
BLOCKERS = {"company", "referrer", "employer", "manager", "reference", "pronouns", "confirm"}


def norm(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9]+", " ", text.lower())).strip()


def _signals(field: dict) -> list[tuple[str, str]]:
    out = [("label", norm(field["label"])), ("aria", norm(field["aria"])),
           ("placeholder", norm(field["placeholder"])), ("name", norm(field["name"]))]
    return [(k, v) for k, v in out if v]


def match_v1(field: dict) -> dict:
    """First release: exact label or name equals a profile key."""
    for key in PROFILE:
        if norm(field["label"]) == norm(key) or norm(field["name"]) == norm(key):
            return _fill(field, key, "exact label/name", 1.0)
    return _miss(field, "no exact label or name match")


def match_v2(field: dict) -> dict:
    """Normalised signals, synonym table, autocomplete hints, blockers, select-option mapping."""
    signals = _signals(field)
    text = " ".join(v for _, v in signals)
    ac = field["autocomplete"]
    if ac in AUTOCOMPLETE:
        return _fill(field, AUTOCOMPLETE[ac], f"autocomplete={ac}", 0.95)
    blocked = BLOCKERS & set(text.split())
    if blocked:
        return _miss(field, f"skipped on purpose: '{sorted(blocked)[0]}' is not a profile value", skipped=True)
    best = (0.0, "", "")
    for kind, value in signals:
        for key, words in SYNONYMS.items():
            for w in words:
                if value == w:
                    score = 0.9 if kind in ("label", "aria") else 0.8
                elif f" {w} " in f" {value} " and len(w) > 4:
                    score = 0.7
                else:
                    continue
                score += min(len(w), 20) / 400
                if score > best[0]:
                    best = (score, key, f"{kind} '{value}' ~ '{w}'")
    if best[1]:
        return _fill(field, best[1], best[2], round(best[0], 2))
    return _miss(field, _diagnose(field))


def _diagnose(field: dict) -> str:
    if not _signals(field):
        return "field has no label, placeholder, aria-label or name to read"
    return "no synonym matches the label; add a rule if this field is a profile value"


def _option(field: dict, key: str, value: str) -> str | None:
    opts = field["options"]
    if value in opts:
        return value
    aliases = COUNTRY_ALIASES.get(value, [])
    return next((o for o in opts if o in aliases), None)


def _fill(field: dict, key: str, why: str, conf: float) -> dict:
    value = PROFILE[key]
    if field["type"] == "select":
        chosen = _option(field, key, value)
        if chosen is None:
            return _miss(field, f"matched '{key}' but no option equals '{value}'", key=key)
        value = chosen
    return {"id": field["id"], "key": key, "value": value, "why": why, "confidence": conf, "status": "filled"}


def _miss(field: dict, why: str, skipped: bool = False, key: str | None = None) -> dict:
    return {"id": field["id"], "key": key, "value": "", "why": why, "confidence": 0.0,
            "status": "skipped" if skipped else "failed"}


MATCHERS = {"v1": match_v1, "v2": match_v2}
