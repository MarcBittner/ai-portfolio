"""Turns a metric, a split and a period into SQL, using only what metrics.yml defines."""
import contextlib
import datetime as dt
import json
import os
import re
import time
import urllib.request
from pathlib import Path

import yaml

from . import data

LAYER = yaml.safe_load((Path(__file__).parent / "metrics.yml").read_text())
METRICS, SPLITS = LAYER["metrics"], LAYER["splits"]
PERIODS = (4, 13)


def query(warehouse, metric, split, weeks):
    if metric not in METRICS or split not in SPLITS or weeks not in PERIODS:
        raise ValueError("not a defined metric, split or period")
    end = data.TODAY - dt.timedelta(days=1)
    start = end - dt.timedelta(days=weeks * 7 - 1)
    column = f"date '{start}' + (date_diff('day', date '{start}', order_date) // 7 * 7)::int" if split == "week" else split
    order = "1" if split == "week" else METRICS[metric].get("order", "2 desc")
    sql = (f"select {column} as {split}, {METRICS[metric]['sql']} as {metric}\n"
           f"from published.daily_sales\nwhere order_date between '{start}' and '{end}'\n"
           f"group by 1\norder by {order}")
    total_sql = (f"select {METRICS[metric]['sql']} from published.daily_sales "
                 f"where order_date between '{start}' and '{end}'")
    began = time.perf_counter()
    rows = warehouse.rows(sql)
    total = warehouse.rows(total_sql)[0][0]
    return {
        "metric": metric, "label": METRICS[metric]["label"], "means": METRICS[metric]["means"],
        "format": METRICS[metric]["format"], "split": split, "split_label": SPLITS[split]["label"], "weeks": weeks,
        "from": str(start), "to": str(end), "rows": [[str(k), v] for k, v in rows], "total": total, "sql": sql,
        "ms": round((time.perf_counter() - began) * 1000, 1),
        "summary_rows": warehouse.summary_rows, "order_rows": warehouse.order_rows,
        "published_at": warehouse.published_at,
    }


def bridge(warehouse, weeks=4):
    """Why a gross-sales spreadsheet and the net revenue report show different totals."""
    end = data.TODAY - dt.timedelta(days=1)
    start = end - dt.timedelta(days=weeks * 7 - 1)
    gross, cancelled, discounts, refunds, net = warehouse.rows(
        "select sum(gross), sum(cancelled_value), sum(discounts), sum(refunds), sum(net) "
        "from published.daily_sales where order_date between ? and ?", (start, end))[0]
    cancelled_discounts = gross - cancelled - discounts - refunds - net
    return [["Gross sales (the spreadsheet)", gross], ["Cancelled orders", -(cancelled + cancelled_discounts)],
            ["Discounts", -discounts], ["Refunds", -refunds], ["Net revenue (the defined number)", net]]


def _has(text, word):
    return re.search(rf"(?<![a-z]){re.escape(word)}(?![a-z])", text) is not None


def by_words(question):
    text = question.lower()
    undefined = next((w for w in LAYER["not_defined"] if _has(text, w)), None)
    if undefined:
        return {"refused": undefined}

    def best(table):
        hits = [(len(w), key) for key, item in table.items() for w in item["words"] if _has(text, w)]
        return max(hits)[1] if hits else None

    metric = best(METRICS)
    if metric is None:
        return {"refused": None}
    weeks = 13 if re.search(r"quarter|13 weeks|three months|3 months|trend", text) else 4
    return {"metric": metric, "split": best(SPLITS) or "week", "weeks": weeks}


def by_model(question, visitor):
    system = ("Map the question to JSON {\"metric\":..,\"split\":..,\"weeks\":4 or 13}. metric is one of "
              f"{list(METRICS)}; split is one of {list(SPLITS)}. If the question asks for anything else, "
              "answer {\"metric\":null}. JSON only.")
    request = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system},
                                      {"role": "user", "content": question}], "max_tokens": 80}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor, "user-agent": "governed-metrics-desk"})
    with urllib.request.urlopen(request, timeout=8) as response:
        text = json.load(response)["choices"][0]["message"]["content"]
    return json.loads(text[text.index("{"):text.rindex("}") + 1])


def ask(warehouse, question, visitor="anon", model=by_model):
    """A model may choose among defined metrics. It never writes SQL, and undefined requests are refused first."""
    picked, how = by_words(question), "word matching"
    use_model = model is not by_model or bool(os.environ.get("LLM_GATEWAY_URL"))
    if use_model and picked.get("refused") is None:
        # A model that is down or wrong leaves the word matching answer.
        with contextlib.suppress(Exception):
            choice = model(question, visitor)
            if choice.get("metric") in METRICS and choice.get("split") in SPLITS and choice.get("weeks") in PERIODS:
                picked, how = {k: choice[k] for k in ("metric", "split", "weeks")}, "a language model"
    if "refused" in picked:
        word = picked["refused"]
        return {"answered": False,
                "message": (f"\"{word}\" is not a defined number yet." if word
                            else "I cannot tell which number you mean."),
                "defined": [m["label"] for m in METRICS.values()]}
    return {"answered": True, "read_by": how, **query(warehouse, **picked)}
