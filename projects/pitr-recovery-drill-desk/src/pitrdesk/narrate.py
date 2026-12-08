"""Model steps. Each answer is checked by code; a rejected answer is replaced by the rule-based
text and the page says so."""

from __future__ import annotations

from pitrdesk import llm, policy

SYS = "You are a PostgreSQL recovery engineer. Be brief and exact. Use only the facts given."


def rules_summary(p: dict, incident: str) -> str:
    if p["verdict"] == "impossible":
        return (f"Incident: {incident}. No retained base backup precedes {p['target_iso']}, "
                "so point-in-time recovery to that moment is not possible. Fall back to "
                "extracting the affected rows from the oldest retained backup in a scratch "
                "instance and reconciling by hand.")
    head = (f"Incident: {incident}. Restore base backup {p['backup']} and replay WAL to "
            f"{p['until_iso']}.")
    if p["verdict"] == "partial":
        head += f" This is {p['loss_s'] // 60} minutes short of the incident time."
    tail = (f" Estimated {p['total_min']:.0f} minutes against a {p['rto_min']} minute "
            f"objective ({'within' if p['rto_ok'] else 'over'}).")
    return head + tail


def summary(p: dict, incident: str, visitor: str) -> dict:
    fallback = {"text": rules_summary(p, incident), "source": "rules", "model": "",
                "note": ""}
    if p["verdict"] == "impossible" or not llm.configured():
        return fallback
    facts = (f"Backup {p['backup']}; recover to {p['until_iso']}; verdict {p['verdict']}; "
             f"estimated {p['total_min']:.0f} min vs objective {p['rto_min']} min. "
             f"Incident: {incident}.")
    try:
        r = llm.chat(SYS, "Write a two-sentence status note for the incident channel. "
                     "Name the backup id and the recovery time exactly as given. " + facts,
                     visitor, max_tokens=90)
    except llm.GatewayUnavailable as exc:
        return {**fallback, "note": f"model unavailable ({exc}); rules wrote the text"}
    text = r["text"].strip()
    if p["backup"] not in text or p["until_iso"][:16] not in text:
        return {**fallback, "note": f"{r['label'] or r['tier']} answer rejected: it did not "
                "cite the backup id and recovery time from the plan; rules wrote the text"}
    return {"text": text, "source": r["label"] or r["tier"], "model": r["model"], "note": ""}


def propose_settings(db_gb: float, rpo_s: int, rto_min: int, current: dict,
                     visitor: str, use_model: bool = True) -> dict:
    """Returns {settings, source, note, evaluation}; settings always satisfy both objectives
    when any grid point can."""
    rules = policy.rules_proposal(db_gb, rpo_s, rto_min)
    base = {"settings": rules, "source": "rules", "model": "", "note": ""}
    if rules is None:
        return {**base, "note": "no setting on the allowed grid meets both objectives"}
    if use_model and llm.configured():
        prompt = (f"Database {db_gb} GB. Objectives: RPO {rpo_s} s, RTO {rto_min} min. "
                  f"Current settings: {current}. Allowed: archive_timeout_s "
                  f"{list(policy.ARCHIVE_TIMEOUT)}, backup_interval_h "
                  f"{list(policy.BACKUP_INTERVAL_H)}, restore_jobs {list(policy.RESTORE_JOBS)}. "
                  "Reply with only a JSON object with those three keys: the cheapest values "
                  "that meet both objectives.")
        try:
            r = llm.chat(SYS, prompt, visitor, max_tokens=60)
            cand, why = policy.validate(policy.parse_json(r["text"]))
            if cand is None:
                base["note"] = f"{r['label'] or r['tier']} proposal rejected: {why}"
            else:
                e = policy.evaluate(db_gb, cand, rpo_s, rto_min)
                if e["rpo_ok"] and e["rto_ok"]:
                    return {"settings": cand, "source": r["label"] or r["tier"],
                            "model": r["model"], "note": "checked: meets both objectives"}
                base["note"] = (f"{r['label'] or r['tier']} proposal rejected: re-evaluated "
                                f"worst case RPO {e['worst_rpo_s']} s, RTO "
                                f"{e['worst_rto_min']} min misses an objective")
        except (llm.GatewayUnavailable, ValueError) as exc:
            base["note"] = f"model proposal unusable ({exc}); rules proposed the settings"
    return base
