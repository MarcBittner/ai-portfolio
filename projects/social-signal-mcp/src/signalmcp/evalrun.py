"""Offline eval: planner tool selection and arguments, spike precision/recall, and the
narration validator against grounded and invented answers. Deterministic, no model.

    python -m signalmcp.evalrun        # prints the table, exit 1 if a gate fails
"""

import sys

from signalmcp import agent, corpus, tools
from signalmcp.planner import plan
from signalmcp.store import seeded

PLAN_CASES = [
    ("What is happening with Quark Sneakers over the last 3 days?", "topic_trend",
     {"brand": "Quark Sneakers", "days": 3}),
    ("Why did Lumen Bikes volume change today?", "topic_trend",
     {"brand": "Lumen Bikes", "days": 1}),
    ("Is Fernhill Tea sentiment trending down this week?", "topic_trend",
     {"brand": "Fernhill Tea", "days": 7}),
    ("Show me posts about Fernhill Tea from the past 2 days", "search_posts",
     {"brand": "Fernhill Tea", "days": 2}),
    ("Any complaints about Quark?", "search_posts", {"brand": "Quark Sneakers", "days": 7}),
    ("Compare all brands over the last 14 days", "compare_brands", {"days": 14}),
    ("Lumen vs Fernhill this week", "compare_brands", {"days": 7}),
    ("Which brand has the most buzz?", "compare_brands", {"days": 7}),
    ("How many records were rejected or duplicated by ingestion?", "ingest_status", {}),
    ("Is the pipeline fresh?", "ingest_status", {}),
    ("Show post microblog:mb12", "get_post", {"post_id": "microblog:mb12"}),
    ("What is the weather in Berlin?", None, {}),
    ("Tell me a joke", None, {}),
    ("What do people say about the company?", None, {}),
]
VALIDATOR_CASES = [
    ("Quark had 12 posts [forum:fr1].", True),
    ("Quark had 99 posts [forum:fr1].", False),
    ("Quark had 12 posts [forum:fr77].", False),
    ("Net sentiment is -0.4 with 12 posts.", True),
    ("Net sentiment is 0.9 with 12 posts.", False),
    ("", False),
]
_FACTS = (["Quark Sneakers over 3 days: 12 posts, net sentiment -0.4, spike days: none.",
           "[forum:fr1] sentiment -0.4: late"], {"forum:fr1"})


def _plan_eval() -> dict:
    tool_ok = arg_ok = abstain_ok = n_tool = n_abs = 0
    misses = []
    for question, tool, args in PLAN_CASES:
        p = plan(question)
        if tool is None:
            n_abs += 1
            abstain_ok += bool(p.abstain)
            if not p.abstain:
                misses.append(question)
            continue
        n_tool += 1
        first = p.steps[0] if p.steps else None
        hit = first is not None and first.tool == tool
        tool_ok += hit
        good = hit and all(first.args.get(k) == v for k, v in args.items())
        arg_ok += good
        if not good:
            misses.append(question)
    return {"tool_selection": tool_ok / n_tool, "argument_extraction": arg_ok / n_tool,
            "abstention": abstain_ok / n_abs, "cases": n_tool + n_abs, "misses": misses}


def _spikes(store) -> set[tuple[str, str]]:
    found = set()
    for b in corpus.BRANDS:
        for d in tools.topic_trend(store, b, 14).daily:
            if d.spike:
                found.add((b, d.date))
    return found


def _spike_eval() -> dict:
    store = seeded()
    expected_before = {("Quark Sneakers", "2026-12-06")}
    before = _spikes(store)
    store.ingest_mixed(corpus.burst())
    after = _spikes(store)
    expected_after = expected_before | {("Lumen Bikes", "2026-12-07")}
    tp = len(after & expected_after)
    return {"precision": tp / len(after) if after else 0.0,
            "recall": tp / len(expected_after),
            "before_burst_exact": before == expected_before,
            "after_burst_exact": after == expected_after}


def _validator_eval() -> dict:
    lines, ids = _FACTS
    right = sum((agent.validate(a, lines, ids) is None) == ok for a, ok in VALIDATOR_CASES)
    return {"accuracy": right / len(VALIDATOR_CASES), "cases": len(VALIDATOR_CASES)}


def run() -> dict:
    planned, spikes, val = _plan_eval(), _spike_eval(), _validator_eval()
    gates = {
        "tool_selection >= 0.9": planned["tool_selection"] >= 0.9,
        "argument_extraction >= 0.9": planned["argument_extraction"] >= 0.9,
        "abstention == 1.0": planned["abstention"] == 1.0,
        "spike precision == 1.0": spikes["precision"] == 1.0,
        "spike recall == 1.0": spikes["recall"] == 1.0,
        "validator == 1.0": val["accuracy"] == 1.0,
    }
    return {"planner": planned, "spikes": spikes, "validator": val, "gates": gates,
            "passed": all(gates.values())}


def main() -> int:
    r = run()
    for name, ok in r["gates"].items():
        print(f"{'PASS' if ok else 'FAIL'}  {name}")
    print(r["planner"], r["spikes"], r["validator"], sep="\n")
    return 0 if r["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
