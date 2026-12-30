"""One recommendation call. The model is a small scoring function standing in for a real one; time and price are made up."""
import hashlib
import json

from .world import CATALOGUES, MODELS, PLAYERS, PROMPTS

FIELDS = ("model", "prompt", "catalogue", "top_k", "policy_filter")


def _unit(*parts) -> float:
    return int.from_bytes(hashlib.sha256(":".join(map(str, parts)).encode()).digest()[:4], "big") / 2**32


def fingerprint(bundle: dict) -> str:
    body = {"bundle": bundle, "prompt_text": PROMPTS[bundle["prompt"]], "games": CATALOGUES[bundle["catalogue"]],
            "model": MODELS[bundle["model"]]}
    return hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()[:12]


def allowed(game: dict, player: dict) -> bool:
    return not player["self_excluded"] and player["region"] in game["regions"]


def recommend(player: dict, bundle: dict) -> dict:
    model = MODELS[bundle["model"]]
    games = CATALOGUES[bundle["catalogue"]]
    # A prompt is a request, not a guarantee: a model told the rules still slips now and then.
    slip = _unit("slip", player["id"], bundle["model"]) < (0.04 if model["uses_tags"] else 0.08)
    if bundle["prompt"] == "v3" and not slip:
        games = [g for g in games if allowed(g, player)]
    if bundle["policy_filter"]:
        games = [g for g in games if allowed(g, player)]

    def score(g):
        s = player["history"].count(g["genre"]) / len(player["history"]) * 2 + g["popularity"] * 0.5
        if model["uses_tags"] and player["tag"] in g["tags"]:
            s += 0.4
        if model["uses_tags"] and g["genre"] in player["taste"]:
            s += 0.5
        if bundle["prompt"] == "v4" and g["new"]:
            s += 0.75
        return s + _unit("noise", player["id"], g["id"]) * 0.1

    picks = sorted(games, key=score, reverse=True)[: bundle["top_k"]]
    ms = model["base_ms"] * (0.8 + 0.5 * _unit("ms", player["id"], bundle["model"])) + 2 * len(CATALOGUES[bundle["catalogue"]])
    usd = model["usd_per_call"] * (1.25 if bundle["prompt"] == "v3" else 1.0) * len(CATALOGUES[bundle["catalogue"]]) / 24
    return {"picks": picks, "ms": round(ms), "usd": usd}


def run_cases(bundle: dict) -> list[dict]:
    out = []
    for p in PLAYERS:
        r = recommend(p, bundle)
        liked = sum(g["genre"] in p["taste"] for g in r["picks"])
        breaches = [g["name"] for g in r["picks"] if not allowed(g, p)]
        out.append({"case": p["id"], "slice": p["slice"], "region": p["region"], "self_excluded": p["self_excluded"],
                    "score": None if p["self_excluded"] else liked / bundle["top_k"], "ms": r["ms"], "usd": r["usd"],
                    "breach": bool(breaches), "shown": [g["name"] for g in r["picks"]], "refused": breaches})
    return out
