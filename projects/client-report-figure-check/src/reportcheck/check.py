"""The rules a drafted line must pass before a person may approve it."""

import hashlib
import re

CITE = re.compile(r"\[([a-z0-9_]+)\]")
NUMBER = re.compile(r"(\$)?(\d[\d,]*(?:\.\d+)?)(\s*(?:%|percent\b|k\b|m\b|x\b|thousand\b|million\b))?", re.IGNORECASE)
WORDS = re.compile(r"\b(half|twice|double[ds]?|triple[ds]?|third|quarter|dozens?|hundreds?|thousands?|millions?)\b", re.IGNORECASE)
UP = re.compile(r"\b(higher|more often|more than|above|ahead|beat[s]?|outperform(?:ed|s)?)\b", re.IGNORECASE)
DOWN = re.compile(r"\b(lower|less often|less than|fewer|below|behind|trail(?:ed|s)?)\b", re.IGNORECASE)
MAX_LINES = 40


def check_line(line: str, figures: dict[str, dict]) -> dict:
    cited = CITE.findall(line)
    plain = CITE.sub(" ", line)
    faults = [f"[{c}] is not a figure of this data" for c in cited if c not in figures]
    known = [figures[c] for c in cited if c in figures]
    numbers = list(NUMBER.finditer(plain))
    for m in numbers:
        dollar, digits, suffix = m.group(1), m.group(2).replace(",", ""), (m.group(3) or "").strip().lower()
        said = m.group(0).strip()
        if suffix not in ("", "%", "percent"):
            faults.append(f"{said}: write the number in full")
            continue
        unit = "$" if dollar else "%" if suffix else None
        places = len(digits.partition(".")[2])
        if not any(
            (f["unit"] == unit if unit else f["unit"] in ("", "days")) and round(f["value"], places) == float(digits)
            for f in known
        ):
            faults.append(f"{said} does not match a figure cited on this line")
    spelled = WORDS.search(plain.replace("second order", ""))
    if spelled:
        faults.append(f"'{spelled.group(0)}' is an amount in words; write the figure and cite it")
    notes = []
    up, down = UP.search(plain), DOWN.search(plain)
    if up or down:
        if len(known) == 2 and known[0]["unit"] == known[1]["unit"] and bool(up) != bool(down):
            first, second = known[0]["value"], known[1]["value"]
            if (up and not first > second) and (down and not first < second):
                word = (up or down).group(0)
                faults.append(f"says '{word}', but {known[0]['shown']} against {known[1]['shown']} is not")
        else:
            notes.append("comparison not checked: cite exactly two figures of one kind, the subject first")
    if not numbers and not known and not faults:
        notes.append("no figure on this line: the approver has to judge it")
    return {"line": line, "faults": faults, "notes": notes, "cited": [f["id"] for f in known]}


def check_draft(draft: str, figures: list[dict]) -> dict:
    lines = [x.strip() for x in draft.splitlines() if x.strip()]
    by_id = {f["id"]: f for f in figures}
    results = [check_line(x, by_id) for x in lines[:MAX_LINES]]
    if len(lines) > MAX_LINES:
        results.append({"line": "…", "faults": [f"more than {MAX_LINES} lines"], "notes": [], "cited": []})
    failed = sum(1 for r in results if r["faults"])
    ready = bool(results) and not failed and any(r["cited"] for r in results)
    return {"lines": results, "failed": failed, "ready": ready}


def approve(draft: str, figures: list[dict], reviewer: str) -> dict:
    reviewer = " ".join(reviewer.split())
    if not reviewer or len(reviewer) > 60:
        raise ValueError("reviewer: enter your name, up to 60 characters")
    result = check_draft(draft, figures)
    if not result["ready"]:
        raise ValueError(f"draft: {result['failed']} line(s) fail, or no line cites a figure; nothing was approved")
    by_id = {f["id"]: f for f in figures}
    used = list(dict.fromkeys(c for r in result["lines"] for c in r["cited"]))
    body = "\n".join(CITE.sub("", r["line"]).replace("  ", " ").replace(" .", ".").strip() for r in result["lines"])
    sources = "\n".join(f"- {by_id[c]['label']}: {by_id[c]['shown']}" for c in used)
    text = f"{body}\n\nFigures used\n{sources}\n\nApproved by {reviewer}"
    return {"release": text, "sha256": hashlib.sha256(text.encode()).hexdigest()}


def sample_draft(figures: list[dict], flawed: bool) -> str:
    by_id = {f["id"]: f for f in figures}

    def s(ident):
        return by_id[ident]["shown"] if ident in by_id else "0"

    rate = by_id["holiday_rate"]["value"]
    other = by_id.get("other_rate", {}).get("value", rate)
    lines = [
        f"We gained {s('holiday_buyers')} new holiday buyers [holiday_buyers].",
        f"{s('holiday_second')} of them ordered again [holiday_second] within {s('window_days')} [window_days].",
        f"That is {f'{rate + 7:.1f}%' if flawed else s('holiday_rate')} of holiday buyers [holiday_rate].",
        f"Those second orders brought {s('second_revenue')} [second_revenue].",
    ]
    if "other_rate" in by_id and rate != other:
        word = "more often than" if (rate > other) != flawed else "less often than"
        lines.append(f"Holiday buyers came back [holiday_rate] {word} buyers of other months [other_rate].")
    lines.append("Next, we suggest a follow-up email in January.")
    return "\n".join(lines)
