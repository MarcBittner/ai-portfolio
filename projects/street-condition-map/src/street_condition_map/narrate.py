"""The model may phrase the answer; every number in it must be one the code computed."""

import re

NUM = re.compile(r"\d[\d,]*(?:\.\d+)?")


def template(facts: dict, label: str) -> str:
    if not facts["total"]:
        return f"Nothing matches {label}."
    parts = [f"{facts['total']} detections match {label}."]
    if facts["top_district"]:
        parts.append(f"Most are in {facts['top_district']} ({facts['top_district_count']}).")
    if facts["high_severity"]:
        parts.append(f"{facts['high_severity']} are high severity.")
    return " ".join(parts)


def allowed(facts: dict) -> set[str]:
    nums = {"1", "2", "3"} | {str(facts["total"]), str(facts["top_district_count"]), str(facts["high_severity"])}
    nums |= {str(v) for v in facts["by_category"].values()} | {str(v) for v in facts["by_district"].values()}
    nums |= {str(h["count"]) for h in facts["hotspots"]}
    return nums


def check(text, facts: dict) -> tuple[str | None, list[str]]:
    if not isinstance(text, str) or not text.strip():
        return None, ["empty reply"]
    text = text.strip().strip('"')
    problems = []
    if len(text) > 400:
        problems.append("too long")
    if re.search(r"https?://|www\.", text):
        problems.append("contains a link")
    ok = allowed(facts)
    bad = [n for n in NUM.findall(text) if n.rstrip(".,") not in ok]
    if bad:
        problems.append("number(s) not computed by the query: " + ", ".join(bad))
    return (None, problems) if problems else (text, [])


def prompt(question: str, facts: dict) -> str:
    cats = ", ".join(f"{k}: {v}" for k, v in list(facts["by_category"].items())[:3]) or "none"
    return (f"Question: {question}\nFacts: total {facts['total']}; top district {facts['top_district']} "
            f"({facts['top_district_count']}); high severity {facts['high_severity']}; by category {cats}.\n"
            "Answer in two short sentences using only these numbers.")
