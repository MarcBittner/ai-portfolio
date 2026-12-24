"""The weekly note to leadership. Code writes the facts; the model writes the ask and code checks it."""
import json
import os
import re
import urllib.request

SYSTEM = ("You are a VP of Engineering on tree-measuring systems for forestry machines. The chief executive already "
          "has the facts below. Write only the one decision you need from them this week and why, in two or three "
          "plain sentences, under 60 words. Use only the facts. Write every number the way the facts do. A machine "
          "fault is never a commitment. No headings, no markdown, no greeting.")

MACHINE = re.compile(r"\b[A-Z]{2}-\d{2}\b")
NUMBER = re.compile(r"(?<![A-Z]-)\b\d+(?:\.\d+)?")


def facts(field: dict, check: dict, plan: dict) -> list[str]:
    out = [f"Release {check['release']}: {check['decision']}"]
    out += [f"In {r['label'].lower()}, release {check['release']}: {', '.join(r['failures'])}."
            for r in check["rows"] if r["failures"]]
    faults: dict[str, list[str]] = {}
    for m in field["machines"]:
        if m["todo"]:
            faults.setdefault("; ".join(m["todo"]), []).append(m["id"])
    out += [f"Machine fault on {', '.join(ids)}: {todo}." for todo, ids in faults.items()]
    out += [f"Commitment '{i['name']}' is due week {i['due']} and finishes week {i['finish']}."
            for i in plan["items"] if i["kind"] == "commitment" and i["late_weeks"]]
    out.append(f"Commitments late: {plan['late_commitments']}. {plan['invest_pct']}% of capacity is held for long-term "
               "work.")
    busiest = max(plan["teams"], key=lambda t: t["load_pct"])
    out.append(f"Busiest team: {busiest['label']}, loaded {busiest['load_pct']}% of the season.")
    return out


def problem(text: str, lines: list[str], release: str, ships: bool) -> str:
    known = " ".join(lines)
    numbers = {float(n) for n in NUMBER.findall(known)}
    made_up = [n for n in NUMBER.findall(text) if float(n) not in numbers]
    if made_up:
        return f"Model draft used a number that is not in the facts: {made_up[0]}"
    unknown = sorted(set(MACHINE.findall(text)) - set(MACHINE.findall(known)))
    if unknown:
        return f"Model draft named a machine that is not in the facts: {unknown[0]}"
    if any(MACHINE.search(x) and "commitment" in x.lower() for x in re.split(r"(?<=[.!?])\s+", text)):
        return "Model draft called a machine fault a commitment"
    if len(text.split()) > 90 or not text.rstrip().endswith((".", "?", "!")):
        return "Model draft ran long or was cut off"
    if release not in text:
        return "Model draft did not name the release"
    clear = re.search(rf"{re.escape(release)}[^.]*\b(pass|ship|roll)", text, re.IGNORECASE)
    held = re.search(r"\b(held|hold|holding|not ship|fails?|block)", text, re.IGNORECASE)
    if not ships and clear and not held:
        return "Model draft cleared a release that is held"
    if ships and re.search(rf"{re.escape(release)} (is|stays) (held|blocked)", text, re.IGNORECASE):
        return "Model draft held a release that passes"
    return ""


def template(release: str, ships: bool, plan: dict) -> str:
    first = (f"Approve the staged rollout of release {release}." if ships
             else f"Keep release {release} off the machines until it passes.")
    late = plan["late_commitments"]
    second = (f"Then choose: hold less than {plan['invest_pct']}% for long-term work, add people, or move a partner "
              f"date. Commitments late: {late}." if late else
              f"No partner commitment is late with {plan['invest_pct']}% held for long-term work.")
    return f"{first} {second}"


def gateway(system: str, prompt: str, visitor: str) -> tuple[str, str]:
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                         "max_tokens": 160}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor,
                 "user-agent": "thinning-machine-release-desk"})
    with urllib.request.urlopen(req, timeout=40) as r:
        d = json.load(r)
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return d["choices"][0]["message"]["content"].strip(), d.get("x_label") or d.get("x_tier") or "language model"


def write(lines: list[str], release: str, ships: bool, plan: dict, visitor: str = "", chat=gateway) -> dict:
    reason = "Model unavailable"
    if chat is not gateway or os.environ.get("LLM_GATEWAY_URL"):
        try:
            text, label = chat(SYSTEM, "Facts:\n" + "\n".join(lines), visitor)
            reason = problem(text, lines, release, ships)
            if not reason:
                return {"ask": text, "source": label, "checked": "No number or machine outside the facts",
                        "facts": lines}
        except (OSError, RuntimeError, KeyError, ValueError, IndexError):
            reason = "Model unavailable"
    return {"ask": template(release, ships, plan), "source": "Built from the facts, no model", "checked": reason,
            "facts": lines}
