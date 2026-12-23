"""Knowledge cards and governed answers, both generated from the dbt YAML."""
import json
import os
import re
import urllib.request

import yaml

from . import warehouse as wh

PATIENT = re.compile(r"\b(which patients?|patient (names?|list|records?|details?)|who (was|is|got)|diagnos\w*|mrn|"
                     r"date of birth|dob|ssn|address(es)?|phone)\b", re.IGNORECASE)
SYSTEM = ("You map a question about healthcare marketing results to one metric and one dimension. Reply with JSON "
          'only: {"metric": "...", "dimension": "..." or null}. Use only the names listed. '
          'If no listed metric answers the question, reply {"metric": null}.')


def semantic() -> dict:
    return yaml.safe_load((wh.DBT / "metrics.yml").read_text())


def cards() -> list[dict]:
    models, metrics = wh.schema(), semantic()["metrics"]
    out = []
    for name in wh.GOLD:
        m = models[name]
        out.append({"model": name, "meaning": m["description"], "grain": m["meta"]["grain"],
                    "joins": m["meta"]["joins"], "limits": m["meta"]["limits"],
                    "columns": [{"name": c["name"], "meaning": c.get("description", "")} for c in m["columns"]],
                    "metrics": [{"name": k, "definition": v["definition"]}
                                for k, v in metrics.items() if name in v["models"]]})
    return out


def card_text(card: dict) -> str:
    """The exact text an agent is given about one table."""
    lines = [f"# {card['model']}", card["meaning"], f"Grain: {card['grain']}", f"Joins: {card['joins']}", "Limits:"]
    lines += [f"- {x}" for x in card["limits"]] + ["Columns:"]
    lines += [f"- {c['name']}: {c['meaning']}" for c in card["columns"]] + ["Metrics:"]
    lines += [f"- {m['name']}: {m['definition']}" for m in card["metrics"]]
    return "\n".join(lines)


def match(question: str, table: dict) -> str | None:
    low = question.lower()
    hits = [(len(w), name) for name, spec in table.items() for w in spec["words"] if w in low]
    return max(hits)[1] if hits else None


def gateway(system: str, prompt: str, visitor: str) -> str:
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                         "max_tokens": 80}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor, "user-agent": "campaign-context-layer"})
    with urllib.request.urlopen(req, timeout=15) as r:
        d = json.load(r)
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return d["choices"][0]["message"]["content"]


def pick(question: str, visitor: str = "", chat=gateway) -> tuple[str | None, str | None, str]:
    sem = semantic()
    metric, dim = match(question, sem["metrics"]), match(question, sem["dimensions"])
    if metric:
        return metric, dim, "word rules"
    if chat is gateway and not os.environ.get("LLM_GATEWAY_URL"):
        return None, dim, "word rules"
    listing = "\n\n".join(card_text(c) for c in cards()) + f"\n\nDimensions: {', '.join(sem['dimensions'])}"
    try:
        raw = chat(SYSTEM, f"{listing}\n\nQuestion: {question}", visitor)
        got = json.loads(re.search(r"\{.*\}", raw, re.DOTALL).group(0))
        # Only names that exist in the semantic layer get through, whatever the model says.
        if got.get("metric") in sem["metrics"]:
            d = got.get("dimension")
            return got["metric"], d if d in sem["dimensions"] else dim, "language model, checked against the layer"
    except (OSError, RuntimeError, KeyError, ValueError, AttributeError):
        pass
    return None, dim, "word rules"


def ask(store, question: str, visitor: str = "", chat=gateway) -> dict:
    if PATIENT.search(question):
        return {"answered": False, "reason": "Refused. The warehouse holds campaign totals only, "
                                             "with no patient level data to return."}
    sem = semantic()
    metric, dim, how = pick(question, visitor, chat)
    if not metric:
        names = ", ".join(m["label"].lower() for m in sem["metrics"].values())
        return {"answered": False, "reason": f"No governed metric answers this. Defined metrics: {names}."}
    spec = sem["metrics"][metric]
    model = "gld_channel_week" if dim == "channel" else "gld_campaign_week"
    if model not in spec["models"]:
        card = next(c for c in cards() if c["model"] == model)
        return {"answered": False, "reason": f"{spec['label']} cannot be split by {dim}. {card['limits'][0]}"}
    column = sem["dimensions"][dim]["column"] if dim else None
    where, params = "", []
    for col in ("client_name", "service_line", "market"):
        for value, in store.db.execute(f"select distinct {col} from gld_campaign_week").fetchall():
            if value.lower() in question.lower() and (model == "gld_campaign_week" or col == "client_name"):
                where += (" and " if where else " where ") + f"{col} = ?"
                params.append(value)
    group = f"{column}, " if column else ""
    order = column if dim == "week" else "2 desc" if column else "1"
    sql = (f"select {group}{spec['expr']} as {metric}\nfrom {model}{where}"
           + (f"\ngroup by {column}" if column else "") + f"\norder by {order}")
    cols, rows = store.query(sql, params)
    status = store.status()
    card = next(c for c in cards() if c["model"] == model)
    return {"answered": True, "metric": spec["label"], "definition": spec["definition"], "sql": sql,
            "filters": params, "columns": cols, "rows": rows, "limits": card["limits"], "matched_by": how,
            "as_of": status["published_week"], "stale": status["held"]}


def client_note(store, client: str) -> dict:
    """The account team's Monday note, built only from governed metrics."""
    status = store.status()
    if status["held"]:
        return {"ready": False, "text": f"Not written. The {status['loaded_week']} load is on hold, "
                                        "so this note would report last week as this week."}
    sem = semantic()["metrics"]
    sql = (f"select week_start, {sem['spend']['expr']}, {sem['referrals']['expr']}, {sem['cost_per_referral']['expr']} "
           "from gld_campaign_week where client_name = ? group by week_start order by week_start desc limit 2")
    _, rows = store.query(sql, [client])
    if len(rows) < 2:
        return {"ready": False, "text": "Unknown client."}
    (week, spend, refs, cpr), (_, _, _, prior) = rows
    change = "up" if cpr > prior else "down"
    return {"ready": True, "text": (
        f"{client}, week of {week}\n\nMedia spend: ${spend:,.0f}\nReferrals: {refs:,}\n"
        f"Cost per referral: ${cpr:,.2f}, {change} from ${prior:,.2f} the week before.\n\n"
        "Referrals are vendor attributed counts. They do not show that an ad caused a visit.")}
