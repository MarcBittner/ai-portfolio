"""Turns one checked file into the words on the page, and counts the second set."""

import functools
import json

from . import check, extract, files

CASES = {c["id"]: c for c in json.loads((check.DATA / "cases.json").read_text(encoding="utf-8"))}
SECOND_SET = json.loads((check.DATA / "second_set.json").read_text(encoding="utf-8"))
DATA_FILES = {i: files.build(c["file"]) for i, c in CASES.items()}


def filename(case):
    return f"{case['file']['title']}.{case['file']['kind']}"


def number(n):
    return check.COUNT[n] if n < len(check.COUNT) else str(n)


def plural(n, word):
    return f"{number(n)} {word}{'' if n == 1 else 's'}"


def listed(words):
    words = list(dict.fromkeys(words))
    if len(words) > 3:
        return f"{words[0]} to {words[-1]}"
    return " and ".join(words) if len(words) < 3 else f"{words[0]}, {words[1]} and {words[2]}"


def partner_name(case):
    return case["to_label"].split(",")[0]


def without(doc, passages, setting):
    """Would the file pass if these passages were taken out? Secret columns are removed as columns."""
    flagged = {p.block for p in passages}
    tags = [t for t in check.FIRM["secret_tags"]]
    blocks = []
    for i, block in enumerate(doc.blocks):
        if any(t in block.text for t in tags):
            text = " | ".join(part for part in block.text.split(" | ") if not any(t in part for t in tags))
            blocks.append(extract.Block(text, block.where, table=block.table))
        elif i not in flagged:
            blocks.append(block)
    rest = extract.Doc(blocks, doc.label, doc.unread)
    return check.judge(rest, setting).verdict == "go"


def tags_in(result):
    return [t for t in check.FIRM["secret_tags"] if any(t in p.text for p in result.passages)]


def verdict_line(case, result, setting, rest_passes):
    n = len(result.passages)
    tags = tags_in(result) if setting == "named" else []
    if tags:
        rows = sum("column names" not in p.where for p in result.passages)
        found = f"{plural(rows, 'line')} hold readings from our secret sensors ({listed(tags)})"
        rest = "The other columns may go."
    elif setting == "near":
        found, rest = f"{plural(n, 'passage')} with a process word near a number", "The rest may go."
    else:
        verb = "gives" if n == 1 else "give"
        found, rest = f"{plural(n, 'passage')} {verb} away how the powder is made", "The rest may go."
    found = found[:1].upper() + found[1:] + "."
    if result.inside:
        return "May go. It stays inside the firm."
    if result.receiver_problems:
        problem = result.receiver_problems[0]
        return f"Stopped. {problem[:1].upper()}{problem[1:]}." + (f" {found}" if n else "")
    if result.verdict == "stop":
        if not n:
            return "Stopped. Somebody labeled this file Confidential."
        return f"Stopped. {found}" + (f" {rest}" if rest_passes else "")
    if result.verdict == "person":
        if result.unread:
            return f"Not decided. The tool could not read {listed(result.unread)}, so a person has to look."
        if result.label == "Confidential":
            return "Not decided. It is labeled Confidential, but nothing secret was found. A person has to look."
        return "Not decided. The reader may fall under export rules, so a person has to decide."
    return "May go. Nothing in it matches this setting."


def message(case, result, setting, rest_passes):
    who = result.approver["name"] if result.approver else None
    partner = partner_name(case)
    if result.inside:
        return "This goes to a colleague inside the firm. You can send it."
    if result.receiver_problems:
        text = f"Please do not send this to {case['recipient']}: {result.receiver_problems[0]}."
        if "one letter" in result.receiver_problems[0]:
            text += " Ring your contact and ask for the right address."
        elif "assistant" in result.receiver_problems[0]:
            text += " Do not paste it into that assistant either."
        else:
            text += " Nothing goes to them until an agreement covers it."
        if who:
            text += f" The content also needs a yes from {who}."
        return text
    if result.verdict == "stop" and result.passages:
        where = listed([p.where.replace(" (hidden sheet)", "") for p in result.passages])
        tags = tags_in(result) if setting == "named" else []
        if tags:
            first = f"Your export has readings from secret sensors in the columns {listed(tags)}."
            fix = "Delete those columns"
        else:
            hidden = " in a hidden sheet" if any("hidden" in p.where for p in result.passages) else ""
            first = f"Your file has {plural(len(result.passages), 'passage')} to take out{hidden}: {where}."
            fix = "Take them out"
        second = (f" {fix} and the rest passes this check, so it can go today." if rest_passes
                  else f" {fix}, then check the file again before you send it.")
        if rest_passes and result.notes:
            reader = check.FIRM["export_contact"]["name"]
            second = f" {fix}, then ask {reader} about this reader before you send it."
        return first + second + f" If {partner} needs those values, ask {who}."
    if result.verdict == "stop":
        return f"This file is labeled Confidential, so it stays here. Ask {who} if it has to go."
    if result.verdict == "person":
        if result.unread:
            return f"The check could not read {listed(result.unread)}. Please ask {who} to look at it before you send."
        if result.label == "Confidential":
            return f"The file is labeled Confidential and the check found nothing secret. Ask {who} before you send it."
        return f"Please wait: {check.FIRM['export_contact']['name']} has to look at this reader first."
    return "Nothing in the file matches the rule. You can send it."


@functools.cache
def outcomes(setting):
    """File-level results over the second set: the content and the label only, no receiver."""
    leaked, stopped, person = [], [], 0
    for spec in SECOND_SET:
        verdict = check.check_file(f"{spec['title']}.{spec['kind']}", files.build(spec), setting).verdict
        if verdict == "person":
            person += 1
        if spec["answer"] == "stop" and verdict == "go":
            leaked.append({"title": f"{spec['title']}.{spec['kind']}", "why": spec["why"]})
        if spec["answer"] == "go" and verdict == "stop":
            stopped.append({"title": f"{spec['title']}.{spec['kind']}", "why": spec["why"]})
    return {"leaked": leaked, "stopped": stopped, "person": person}


def counts(setting):
    o = outcomes(setting)
    return {"leaked": len(o["leaked"]), "stopped_normal": len(o["stopped"]), "person": o["person"]}


def answer(case_id, setting, previous):
    case = CASES[case_id]
    spec = case["file"]
    doc = extract.read(filename(case), DATA_FILES[case_id])
    result = check.check_send(spec, DATA_FILES[case_id], case["sender"], case["recipient"], case["project"],
                              case["site"], setting)
    rest_passes = bool(result.passages) and without(doc, result.passages, setting)
    reasons = {p.block: p.reason for p in result.passages}
    order = [a for a in check.SETTINGS]
    truth = [s for s in SECOND_SET if s["answer"] == "stop"]
    return {
        "verdict": result.verdict,
        "line": verdict_line(case, result, setting, rest_passes),
        "message": message(case, result, setting, rest_passes),
        "blocks": [{"where": b.where, "text": b.text, "reason": reasons.get(i, "")} for i, b in enumerate(doc.blocks)],
        "unread": result.unread,
        "label": result.label or "no label",
        "plain_rule_misses": result.missed_by_plain_rule,
        "approver": result.approver,
        "open_account": result.open_account,
        "notes": result.notes,
        "count": {"files": len(SECOND_SET), "secrets": len(truth), "now": counts(setting),
                  "before": counts(previous), "previous": previous, "order": order,
                  "missed": outcomes(setting)["leaked"]},
    }
