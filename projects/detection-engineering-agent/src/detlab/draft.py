"""Draft a detection from a threat description: model first, rule-based template as the labelled fallback."""

import re

from detlab import model, rules
from detlab.telemetry import THREATS, replay

TEMPLATES = {
    "credential_stuffing": {"source": "auth", "where": [{"field": "outcome", "op": "eq", "value": "failure"},
                                                         {"field": "action", "op": "eq", "value": "login"}],
                            "group_by": "ip", "window_s": 300, "min_count": 5},
    "service_key_exfil": {"source": "api_gw", "where": [{"field": "role", "op": "eq", "value": "service_role"}],
                          "group_by": "ip", "window_s": 600, "min_count": 10},
    "iam_priv_esc": {"source": "cloudtrail", "where": [{"field": "action", "op": "in",
                                                         "value": ["AttachUserPolicy", "CreateAccessKey", "PutUserPolicy"]}],
                     "group_by": "actor", "window_s": 3600, "min_count": 1},
    "k8s_secret_theft": {"source": "k8s_audit", "where": [{"field": "action", "op": "in", "value": ["exec", "secrets/get"]}],
                         "group_by": "actor", "window_s": 600, "min_count": 3},
    "signup_abuse": {"source": "auth", "where": [{"field": "action", "op": "eq", "value": "signup"}],
                     "group_by": "ip", "window_s": 600, "min_count": 10},
    "pg_copy_exfil": {"source": "pg_audit", "where": [{"field": "action", "op": "in",
                                                        "value": ["copy_to_program", "copy_to_stdout"]}],
                      "group_by": "actor", "window_s": 3600, "min_count": 1},
}

SYSTEM = "You write one detection rule as one flat JSON object for a SQL event store. Reply with the JSON object only."
EXAMPLES = {
    "pg_audit": ("a role reading a very large table repeatedly",
                 '{"source":"pg_audit","filters":["action=select","bytes>=50000"],"group_by":"actor","window_s":900,"min_count":10}'),
    "auth": ("one address trying one account's password many times",
             '{"source":"auth","filters":["outcome=failure"],"group_by":"actor","window_s":600,"min_count":15}'),
}
FILTER = re.compile(r"^\s*(\w+)\s*(!=|>=|<=|=)\s*(.+?)\s*$")


def vocab(source: str) -> str:
    con = replay(1).con
    parts = []
    for col in ("action", "outcome", "role", "asn"):
        vals = [r[0] for r in con.execute(f"SELECT DISTINCT {col} FROM events WHERE source=? AND {col}!='' ORDER BY 1", (source,))]
        if vals:
            parts.append(f"{col}: {'|'.join(vals)}")
    return "; ".join(parts)


def prompt_for(text: str, source: str = "auth") -> str:
    ex_src = "pg_audit" if source != "pg_audit" else "auth"
    ex_threat, ex = EXAMPLES[ex_src]
    return (f"Source: {source}. Fields and values: {vocab(source)}; also actor, ip, tenant, target, bytes. "
            "A filter is field=value, field!=value, field>=number, or field=a|b. min_distinct is optional, as field:number.\n"
            f"Example, threat '{ex_threat}': {ex}\n"
            f"Threat: {text}\nJSON:")


def expand(cand: dict) -> dict:
    """Turn the flat filter strings a small model can write into rule clauses; nested clauses pass through."""
    out = {k: v for k, v in cand.items() if k != "filters"}
    where = list(out.get("where") or []) if isinstance(out.get("where"), list) else []
    for f in cand.get("filters") or []:
        m = FILTER.match(f) if isinstance(f, str) else None
        if not m:
            where.append({"field": str(f), "op": "?", "value": ""})
            continue
        field_, sym, val = m.groups()
        many = "|" in val
        vals = [int(x) if x.isdigit() else x for x in val.split("|")]
        if sym == "=":
            where.append({"field": field_, "op": "in" if many else "eq", "value": vals if many else vals[0]})
        elif sym == "!=":
            where.append({"field": field_, "op": "not_in" if many else "ne", "value": vals if many else vals[0]})
        else:
            where.append({"field": field_, "op": "gte" if sym == ">=" else "lte", "value": vals[0]})
    out["where"] = where
    for k in ("min_distinct", "min_sum"):
        v = out.get(k)
        if isinstance(v, str) and ":" in v:
            fld, _, n = v.partition(":")
            out[k] = {"field": fld.strip(), "n": int(n) if n.strip().isdigit() else n}
    return out


def match_threat(text: str) -> str | None:
    words = set(re.findall(r"[a-z_\-]+", text.lower()))
    best, score = None, 0
    for tid, t in THREATS.items():
        s = sum(1 for k in t["keywords"] if k in words or any(k in w for w in words))
        if s > score:
            best, score = tid, s
    return best


def rule_based(threat_id: str) -> dict:
    return rules.normalise(TEMPLATES[threat_id])


def draft(threat_id: str | None, text: str, use_model: bool, visitor: str = "") -> dict:
    tid = threat_id if threat_id in THREATS else match_threat(text)
    if tid is None:
        return {"error": "no known threat matches that description; pick one of the listed threats"}
    text = text.strip() or THREATS[tid]["text"]
    out = {"threat": tid, "threat_text": text, "answer_source": "rules", "tier": "none", "rejected": []}
    if use_model:
        res = model.chat(SYSTEM, prompt_for(text, THREATS[tid]["source"]), 100, visitor)
        if res is None:
            out["tier"] = "unconfigured"
        elif res.get("tier") == "error":
            out["tier"], out["model_error"] = "error", res["error"]
        else:
            out.update(tier=res["tier"], model=res["model"], label=res["label"], model_text=res["text"])
            if res["tier"] == "offline":
                out["rule"] = rule_based(tid)
                out["sql"] = rules.show_sql(out["rule"])
                out["violations"] = []
                return out
            cand = rules.parse(res["text"])
            cand = expand(cand) if cand is not None else None
            problems = rules.validate(cand) if cand is not None else ["the reply contained no JSON object"]
            if cand is not None and not problems and cand["source"] != THREATS[tid]["source"]:
                problems = [f"source {cand['source']!r} does not carry the telemetry for this threat "
                            f"({THREATS[tid]['source']})"]
            if not problems:
                bt = rules.backtest(rules.normalise(cand), replay(1), tid)
                if bt["found"] == 0:
                    problems = [f"smoke test: the rule finds none of the {bt['incidents']} incidents on the training replay"]
                elif bt["alerts"] > rules.MAX_ALERTS_PER_DAY:
                    problems = [f"smoke test: the rule raises {bt['alerts']} alerts in a day (cap {rules.MAX_ALERTS_PER_DAY})"]
            if not problems:
                out["answer_source"], out["rule"] = "model", rules.normalise(cand)
            else:
                out["rejected"] = problems
    if "rule" not in out:
        out["rule"] = rule_based(tid)
    out["sql"] = rules.show_sql(out["rule"])
    out["violations"] = rules.validate(out["rule"])
    return out


