from .data import CLIENT_SYSTEMS, WORKFLOWS


def rank(available: list[str]) -> list[dict]:
    have = {s for s in available if s in CLIENT_SYSTEMS}
    out = []
    for w in WORKFLOWS:
        missing = [n for n in w["needs"] if n not in have]
        hours = w["volume"] * w["minutes"] * w["automatable"] / 60
        score = hours / (1 + 0.5 * (w["risk"] - 1))
        out.append({**w, "missing": missing, "hours_saved_month": round(hours), "score": 0 if missing else round(score),
                    "ready": not missing})
    out.sort(key=lambda r: (not r["ready"], -r["score"], r["id"]))
    return out
