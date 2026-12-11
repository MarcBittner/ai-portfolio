from intake.data import SCOPES

ORDER = {"basic": 0, "sensitive": 1, "restricted": 2}


def classify(scopes: list[str]) -> dict:
    rows = []
    for s in scopes:
        info = SCOPES.get(s)
        if info is None:
            rows.append({"scope": s, "risk": "unknown", "what": "not in the scope table", "narrower": None})
            continue
        rows.append({"scope": s, "risk": info["risk"], "what": info["what"], "narrower": info.get("narrower")})
    top = max((ORDER.get(r["risk"], 3) for r in rows), default=0)
    return {"rows": rows, "top": ["basic", "sensitive", "restricted", "unknown"][top]}
