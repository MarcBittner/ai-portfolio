"""Says in plain words what the check found: per entry, as the question to expect, and as a memo."""

NEEDS_WORDS = "[Say in one sentence what this code does.]"
CALLS = {"copied": "copied", "public": "from a public source", "before": "accused side had it already", "thin": "too thin",
         "nothing": "no match at these lines"}


def span(r):
    a, b = r
    return f"line {a}" if a == b else f"lines {a} to {b}"


def spans(rs):
    text = ", ".join(str(a) if a == b else f"{a} to {b}" for a, b in rs)
    return ("line " if len(rs) == 1 and rs[0][0] == rs[0][1] else "lines ") + text


def listed(items, most=4):
    items = list(items)
    return ", ".join(items[:most]) + (f" and {len(items) - most} more" if len(items) > most else "")


def mark_text(m):
    if m["kind"] == "swap":
        return f"{m['title']} ({m['count']}, for example {', '.join(m['items'][:2])})"
    if m["kind"] == "comment":
        return f"{m['title']}: \"{m['items'][0]}\""
    return f"{m['title']}: {listed(m['items'], 6)}"


def first_there(p):
    """Is the accused code older than ours, and not only older than the first access?"""
    return p["older"]["theirs"] < p["older"]["ours"]


def finding(p, access=""):
    """One or two sentences on a passage."""
    if p is None:
        return "No matching code was found at these lines."
    if p["verdict"] == "public":
        rest = ("All of the matching code is there." if p["public_share"] == 100 else
                f"{p['public_share']}% of the matching code is there. The rest carries too few marks of its own.")
        return f"Both sides have code that is also in {p['origin'] or p['source']}. {rest}"
    if p["verdict"] == "before":
        old = p["older"]
        when = f"{'The' if old['all'] else 'Most of the'} accused code dates from {old['theirs']}."
        if first_there(p):
            return f"{when} Ours dates from {old['ours']}, so ours cannot be the source of it."
        if access and old["theirs"] < access:
            return f"{when} That is before the first access on {access}."
        return f"{when} Line by line, it is older than ours or older than the first access."
    if p["verdict"] == "thin":
        return ("The shape is the same, but it is a common shape. "
                + (f"The only mark is {mark_text(p['marks'][0])}." if len(p["marks"]) == 1 else
                   "No unusual number, invented name, comment or typing error is shared." if not p["marks"] else
                   f"It carries {p['weight']} marks, fewer than you ask for."))
    start = ""
    if p["near"]:
        start = f"The code around it is {p['near']}. These lines are not in it. "
    return f"{start}Both sides have {'; '.join(mark_text(m) for m in p['marks'])}."


def question(p, access=""):
    """What the other side will ask about this passage, and the answer that the file supports."""
    if p is None:
        return "Where exactly is the copied code?", "There is no answer. These lines do not match."
    v, origin = p["verdict"], p["origin"] or p["source"]
    if v == "public":
        return (f"Did you check whether this code is in {origin}?", "Yes, and it is. The entry has to go.")
    if v == "before":
        day = p["older"]["theirs"]
        if first_there(p):
            return "Which side had this code first?", f"The accused side, on {day}. The entry has to go."
        return "Did they have this code before they saw ours?", f"Yes, on {day}. The entry has to go."
    if v == "thin":
        return ("Would two programmers who never met write this the same way?", "Quite possibly. The entry has to go.")
    if p["near"]:
        return (f"Is this not simply {p['near']}?",
                f"The surrounding code is. {spans(p['ours']['lines']).capitalize()} of {p['ours']['file']} are not in it, "
                f"and the accused file has them at {spans(p['theirs']['lines'])}.")
    kinds = {m["kind"] for m in p["marks"]}
    if "swap" in kinds:
        m = next(m for m in p["marks"] if m["kind"] == "swap")
        return ("The names are different. How can this be the same code?",
                f"{m['count']} names have exactly one counterpart, and {p['tokens']} code tokens stand in the same order.")
    if "numbers" in kinds:
        m = next(m for m in p["marks"] if m["kind"] == "numbers")
        return ("Could these numbers be an industry standard?",
                f"None of the public sources supplied has {listed(m['items'], 6)}. Ask the client where they came from.")
    return ("Could both sides have this from somewhere else?",
            "None of the public sources supplied has it. Name the sources you searched.")


HEAD = {
    "holds": "Holds", "narrow": "Narrow it", "remove": "Take it out", "restore": "Put it back", "overruled": "Kept with a reason",
}


def advice(e, entry, p):
    s = e["status"]
    if s == "narrow":
        a, b = e["fix"]["ours"], e["fix"]["theirs"]
        lead = "The entry cites far more than matches." if e["why"] == "wide" else "The entry leaves out part of the match."
        return f"{lead} The match is in our {span(a)} and the accused {span(b)}."
    if s == "restore":
        return f"The call says \"{CALLS[entry['call']]}\". That does not cover {spans(p['ours']['lines'])}. " + finding(p)
    return None


def describe(m, result):
    """Adds the words to a result."""
    by_id = {p["id"]: p for p in result["passages"]}
    for p in result["passages"]:
        p["text"] = finding(p, m["access"])
        p["question"], p["answer"] = question(p, m["access"])
    for e, entry in zip(result["entries"], m["entries"], strict=True):
        p = by_id.get(e["passage"])
        e["head"] = HEAD[e["status"]]
        e["text"] = advice(e, entry, p) or finding(p, m["access"])
        if e["status"] == "holds" and entry["call"] != "copied":
            e["head"] = "Left out, rightly"
        if p is None:
            e["question"], e["answer"] = question(None)
        elif e["status"] == "narrow" and e["why"] == "wide":
            a, b = entry["ours"]["lines"]
            e["question"] = f"You cite {b - a + 1} of our lines. How many of them match?"
            e["answer"] = f"Only {span(e['fix']['ours'])}. As it stands, the entry overstates the match."
    result["open"] = {
        "calls": sum(e["status"] in ("narrow", "remove", "restore") for e in result["entries"]),
        "missing": len(result["missing"]),
        "words": sum(1 for e, x in zip(result["entries"], m["entries"], strict=True) if x["call"] == "copied" and not x["what"].strip()),
        "wording": sum(1 for e in result["entries"] if e["wording"]),
    }
    return result


def share(n, total):
    return f"{n} of {total} ({round(100 * n / total) if total else 0}%)"


def write(m, result):
    by_id = {p["id"]: p for p in result["passages"]}
    other = m["whose"] == "other"
    pairs = list(zip(result["entries"], m["entries"], strict=True))
    t, o = result["totals"], result["open"]
    left = o["words"] + o["wording"] + (0 if other else o["calls"] + o["missing"])
    out = ["REBUTTAL NOTES ON THE OTHER SIDE'S CODE EXHIBIT" if other else "MEMO TO COUNSEL: SOURCE CODE COMPARISON"]
    out.append(f"DRAFT. {left} open point{'s' if left != 1 else ''}, listed at the end." if left else "No open points.")
    out += ["", "1. What was compared",
            f"{len(m['ours'])} files of the claimant and {len(m['theirs'])} files of the accused side, "
            f"{t['accused']} lines of accused code without blank lines, comments and imports.",
            f"First access: {m['access'] or 'not given'}. Public sources checked: "
            f"{'; '.join(p['source'] or p['name'] for p in m['public'] if p['on']) or 'none'}.",
            f"Names, numbers and texts were ignored when looking for matches, so renamed code is found. A match is at least "
            f"{m['min_run']} code tokens long and needs {m['marks_needed']} marks that a common shape would not explain. "
            "Three unusual numbers count as two marks."]

    def block(e, x, body):
        nonlocal out
        a, b = x["ours"], x["theirs"]
        out += ["", f"Entry {x['id']}. {x['what'].strip() or NEEDS_WORDS}",
                f"Claimant: {a['file']}, {span(a['lines'])}. Accused: {b['file']}, {span(b['lines'])}.", body]

    if other:
        fail = [(e, x) for e, x in pairs if x["call"] == "copied" and e["finding"] != "stands"]
        wide = [(e, x) for e, x in pairs if x["call"] == "copied" and e["finding"] == "stands" and e["fix"]]
        good = [(e, x) for e, x in pairs if x["call"] == "copied" and e["finding"] == "stands" and not e["fix"]]
        out += ["", f"2. Entries that do not support copying: {len(fail)}"]
        for e, x in fail:
            block(e, x, finding(by_id.get(e["passage"]), m["access"]))
        out += ["", f"3. Entries that cite the wrong extent: {len(wide)}"]
        for e, x in wide:
            block(e, x, e["text"])
        out += ["", f"4. Entries we should not attack: {len(good)}"]
        for e, x in good:
            block(e, x, finding(by_id[e["passage"]], m["access"]))
    else:
        keep = [(e, x) for e, x in pairs if x["call"] == "copied"]
        gone = [(e, x) for e, x in pairs if x["call"] != "copied"]
        out += ["", f"2. Entries offered as shared code: {len(keep)}"]
        for e, x in keep:
            body = finding(by_id.get(e["passage"]), m["access"])
            if e["status"] == "overruled":
                body = f"The check disagrees: {body}\nReason for keeping it: {x['reason'].strip()}"
            elif e["status"] != "holds":
                body = f"OPEN: {e['head'].lower()}. {e['text']}"
            block(e, x, body)
        out += ["", f"3. Entries looked at and left out: {len(gone)}"]
        for e, x in gone:
            body = finding(by_id.get(e["passage"]), m["access"])
            if e["status"] == "overruled":
                body = f"The check disagrees: {body}\nReason for leaving it out: {x['reason'].strip()}"
            elif e["status"] != "holds":
                body = f"OPEN: {e['head'].lower()}. {e['text']}"
            block(e, x, body)

    n = 5 if other else 4
    out += ["", f"{n}. How much is left",
            f"A plain comparison reports {share(t['matched'], t['accused'])} accused lines as matching.",
            f"Of these, {t['public']} come from a public source, the accused side had {t['before']} already, "
            f"and {t['thin']} are too thin to say anything.",
            f"That leaves {share(t['left'], t['accused'])}."]
    asked = [by_id[e["passage"]] for e, x in pairs if e["passage"] and x["call"] == "copied" and e["finding"] == "stands"]
    if asked and not other:
        out += ["", f"{n + 1}. Questions to expect"]
        for p in asked:
            out += [f"Q: {p['question']} ({p['ours']['file']})", f"A: {p['answer']}"]
        n += 1
    out += ["", f"{n + 1}. What this comparison cannot say",
            "It cannot say who copied, or why. That is for the court.",
            "It knows only the public sources listed above. A source that nobody supplied would not show.",
            "It takes the dates as given. They should be checked against the repository history."]
    if result["shortened"]:
        out.append("The code repeats itself so much that the search was cut short. Compare smaller parts.")
    todo = []
    for e, x in pairs:
        if not other and e["status"] in ("narrow", "remove", "restore"):
            todo.append(f"Entry {x['id']}: {e['head'].lower()}.")
        if x["call"] == "copied" and not x["what"].strip():
            todo.append(f"Entry {x['id']}: say in one sentence what the code does.")
        if e["wording"]:
            todo.append(f"Entry {x['id']}: \"{listed(e['wording'])}\" is a conclusion for the court, not for an expert.")
    missed = [by_id[i] for i in result["missing"]]
    if not other:
        todo += [f"Not in the exhibit yet: {p['ours']['file']}, {spans(p['ours']['lines'])}." for p in missed]
    if todo:
        out += ["", "OPEN POINTS", *[f"- {x}" for x in todo]]
    if other and missed:
        out += ["", "FOR COUNSEL ONLY: SHARED CODE THAT THEIR EXHIBIT DOES NOT MENTION",
                *[f"- Claimant {p['ours']['file']}, {spans(p['ours']['lines'])}; accused {p['theirs']['file']}, "
                  f"{spans(p['theirs']['lines'])}" for p in missed]]
    return "\n".join(out) + "\n"
