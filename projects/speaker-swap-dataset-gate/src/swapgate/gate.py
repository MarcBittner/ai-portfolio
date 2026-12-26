"""The rules: who spoke, what that does to the expert codes, and whether a dataset version may be cut."""
import hashlib
import json
import math
import re

TOOL = "swapgate rules 1"
ROLES = ("clinician", "participant")
OTHER = {"clinician": "participant", "participant": "clinician"}
CODES = {
    "ideation": ("Suicidal ideation, disclosed", "participant"),
    "side_effect": ("Side effect reported", "participant"),
    "change_talk": ("Change talk", "participant"),
    "risk_question": ("Risk question asked", "clinician"),
    "reflection": ("Reflection", "clinician"),
    "plan": ("Next step agreed", "either"),
}
# The turns of one single person, forced into two groups, reach 4.1 on the sample recordings (tests/test_audio.py).
MIN_SEPARATION = 6.0
MAJORITY = .65
WORDS_LEAD = 1.0

ASK = {
    "void": ("The code was given to the wrong person", 0),
    "beside": ("Never judged as this person's words, next to a code that fell away", 1),
    "confirm": ("The code fits either person, but was given to the wrong one", 2),
    "speaker": ("The recording does not say who this is", 3),
    "split": ("Two people were in one turn", 4),
    "unjudged": ("Never judged as this person's words", 5),
}


class Refused(ValueError):
    pass


def fits(code, role):
    return code is None or CODES[code][1] in (role, "either")


def lean(text):
    """Above 0: sounds like the person who asks. Below 0: like the person who tells."""
    words = re.findall(r"[a-z']+", text.lower().replace("’", "'"))
    asks = 2 * text.count("?") + sum(w in ("you", "your", "you're", "you've") for w in words)
    tells = sum(w in ("i", "my", "me", "i'm", "i've", "i'll") for w in words)
    return asks, tells


def _words_say(turns, voices):
    """Which voice asks more and tells less, or None when the words do not settle it."""
    score = []
    for v in (0, 1):
        pairs = [lean(t["text"]) for t, w in zip(turns, voices, strict=True) if w["voice"] == v]
        score.append(math.log((sum(p[0] for p in pairs) + 1) / (sum(p[1] for p in pairs) + 1)))
    lead = score[0] - score[1]
    return None if abs(lead) < WORDS_LEAD else int(lead < 0)


def _labels_say(turns, voices):
    known = [(t, w) for t, w in zip(turns, voices, strict=True) if w["voice"] is not None]
    total = sum(w["speech"] for _, w in known)
    if not total:
        return None, 0.0
    share = sum(w["speech"] for t, w in known if (t["speaker"] == "clinician") == (w["voice"] == 0)) / total
    return (0 if share >= MAJORITY else 1 if share <= 1 - MAJORITY else None), share


def assess(session, voices, settled=None):
    """`settled`: what a person said after listening. "A" or "B" names the clinician's voice, "labels" confirms the
    transcript as it stands."""
    turns, heard = session["turns"], voices["turns"]
    close = voices["separation"] < MIN_SEPARATION
    words = labels = None
    if not close:
        words = _words_say(turns, heard)
        labels, _ = _labels_say(turns, heard)
    if settled in ("A", "B") and not close:
        clinician = "AB".index(settled)
    elif close or (words is None and labels is None) or (words is not None and labels is not None and words != labels):
        clinician = None
    else:
        clinician = labels if labels is not None else words

    out = []
    for t, w in zip(turns, heard, strict=True):
        role = None if clinician is None or w["voice"] is None else ROLES[int(w["voice"] != clinician)]
        if settled == "labels":
            finding, role = "agrees", t["speaker"]
        elif clinician is None:
            finding = "unknown"
        elif w["why"] in ("neither", "both"):
            finding = w["why"]
        elif w["why"] == "short":
            finding = "short"
        elif role == t["speaker"]:
            finding = "agrees"
        else:
            finding = "unsure" if w["why"] == "unsure" else "swapped"
        out.append(dict(finding=finding, role=role))
    # A turn too short to measure is believed when the measured turns on both sides of it are.
    for i, o in enumerate(out):
        if o["finding"] == "short":
            sides = [next((x["finding"] for x in side if x["finding"] != "short"), "agrees")
                     for side in (out[i + 1:], out[:i][::-1])]
            if "swapped" not in sides and "unsure" not in sides:
                o.update(finding="agrees", role=turns[i]["speaker"], taken=True)
    kinds = {o["finding"] for o in out}
    problems = []
    if settled != "labels":
        if close:
            problems.append("close")
        elif clinician is None:
            problems.append("reversed" if words is not None and labels is not None else "roles")
        if "swapped" in kinds:
            problems.append("swap")
        if "neither" in kinds:
            problems.append("third")
        if "both" in kinds:
            problems.append("joined")
        if not problems and kinds & {"unsure", "short"}:
            problems.append("unsure")
    return dict(clinician_voice=clinician, words_say=words, labels_say=labels, problems=problems, turns=out,
                settled=settled, voices=voices)


def _cut_text(text, share):
    spots = [m.end() for m in re.finditer(r"[.?!]\s+", text) if m.end() < len(text)]
    spots = spots or [m.end() for m in re.finditer(r"\s+", text)] or [len(text)]
    at = min(spots, key=lambda x: abs(x - share * len(text)))
    return text[:at].strip(), text[at:].strip()


def _pieces(session, found, split):
    for i, (t, f) in enumerate(zip(session["turns"], found["turns"], strict=True)):
        row = f"{session['id']}:{i + 1}"
        base = dict(row=row, turn=i, shown=t["speaker"], start=t["start"], end=t["end"], text=t["text"], was=t["code"],
                    finding=f["finding"], role=f["role"], taken=bool(f.get("taken")))
        w = found["voices"]["turns"][i]
        if not split or f["finding"] != "both" or w["split"] is None:
            yield base
            continue
        first, second = _cut_text(t["text"], (w["split"] - t["start"]) / (t["end"] - t["start"]))
        halves = (("a", first, 0, t["start"], w["split"]), ("b", second, 1, w["split"], t["end"]))
        for tag, text, side, start, end in halves:
            role = ROLES[int(w["sides"][side] != found["clinician_voice"])]
            yield dict(base, row=row + tag, text=text, role=role, start=start, end=end)


def rework(session, found, decision, answers):
    """Every row of the session in its new state (in, held, out), and the questions left for an expert."""
    rows, queue = [], []
    for p in _pieces(session, found, decision == "repair"):
        role, code, was, finding = p["role"], p["was"], p["was"], p["finding"]
        ask = None
        if finding == "swapped":
            if code is None:
                ask = "unjudged"
            elif CODES[code][1] == "either":
                ask = "confirm"
            elif not fits(code, role):
                ask = "void"
        elif finding == "both":
            ask = "split"
        elif finding in ("short", "neither", "unsure"):
            ask, role = "speaker", None
        row = dict(row=p["row"], session=session["id"], participant=session["participant"], split=session["split"],
                   turn=p["turn"], start=p["start"], end=p["end"], speaker=role or p["shown"], text=p["text"],
                   code=code, shown=p["shown"], was=was, judged="before", state="in", ask=None, reason=None,
                   taken=p["taken"])
        answer = answers.get(p["row"])
        if decision == "drop":
            row.update(state="out", reason="Session left out")
        elif decision != "repair" and found["problems"]:
            row.update(state="wrong" if finding == "swapped" else "in", speaker=p["shown"], code=was)
        elif finding == "unknown":
            row.update(state="held", code=None, reason="Nobody has said yet who is who in this session")
        elif ask and answer:
            role, code = answer["role"], answer.get("code")
            if role not in ROLES:
                row.update(state="out", code=None, speaker=role, reason="Spoken by someone else", judged="again")
            elif not fits(code, role):
                raise Refused(f"{p['row']}: “{CODES[code][0]}” is a code for the {CODES[code][1]}, not for the {role}.")
            else:
                row.update(speaker=role, code=code, judged="again")
        elif ask:
            row.update(state="held", code=None, ask=ask, speaker=role or p["shown"], reason=ASK[ask][0])
            queue.append(dict(row=p["row"], session=session["id"], turn=p["turn"], ask=ask, role=role, shown=p["shown"],
                              was=was, text=p["text"], start=p["start"], end=p["end"], split=session["split"]))
        rows.append(row)
    void = {q["turn"] for q in queue if q["ask"] == "void"}
    for q in queue:
        if q["ask"] == "unjudged" and {q["turn"] - 1, q["turn"] + 1} & void:
            q["ask"] = "beside"
    for r in rows:
        q = next((q for q in queue if q["row"] == r["row"]), None)
        if q:
            r.update(ask=q["ask"], reason=ASK[q["ask"]][0])
    return rows, queue


def ways_out(session, found, minutes):
    """Repair, start over, or leave out: what each one keeps and what it costs in expert time."""
    if not found["problems"]:
        return []
    turns = len(session["turns"])
    rows, queue = rework(session, found, "repair", {})
    waiting = sum(r["state"] == "held" and not r["ask"] for r in rows)
    ask = len(queue) + waiting
    return [
        dict(way="repair", turns=len(rows), ask=ask, minutes=round(ask * minutes, 1), waiting=waiting,
             codes=sum(bool(r["code"]) for r in rows if r["state"] == "in")),
        dict(way="again", turns=turns, ask=turns, minutes=round(turns * minutes, 1), codes=0),
        dict(way="drop", turns=0, ask=0, minutes=0, codes=0),
    ]


def digest(rows):
    keep = ("row", "participant", "split", "start", "end", "speaker", "text", "code")
    lines = sorted(json.dumps({k: r[k] for k in keep}, sort_keys=True, ensure_ascii=False) for r in rows)
    return hashlib.sha256("\n".join(lines).encode()).hexdigest()[:12]


def original(session):
    return [dict(row=f"{session['id']}:{i + 1}", session=session["id"], participant=session["participant"],
                 split=session["split"], turn=i, start=t["start"], end=t["end"], speaker=t["speaker"], text=t["text"],
                 code=t["code"]) for i, t in enumerate(session["turns"])]


def cut(pairs, state):
    """`pairs`: (session, assessment). Returns the reasons against a version, or the version itself."""
    decisions, answers, floor = state["decisions"], state["answers"], state["floor"]
    before, after, queue, blockers = [], [], [], []
    for session, found in sorted(pairs, key=lambda p: p[0]["id"]):
        before += original(session)
        rows, ask = rework(session, found, decisions.get(session["id"]), answers)
        after += rows
        queue += ask
    left = {s["id"]: f for s, f in pairs if f["problems"] and not decisions.get(s["id"])}
    if left:
        swapped = sum(t["finding"] == "swapped" for f in left.values() for t in f["turns"])
        blockers.append(dict(kind="speakers", sessions=sorted(left), text=(
            f"{len(left)} {'session has' if len(left) == 1 else 'sessions have'} speaker labels the recording does not "
            f"support ({', '.join(sorted(left))}), with {swapped} turns under the wrong person. "
            "Repair them or leave them out.")))
    inside = [r for r in after if r["state"] == "in"]

    def count(rows, code, split):
        return sum(r["code"] == code and r["split"] == split for r in rows)

    wrong = {f"{s['id']}:{i + 1}" for s, f in pairs for i, t in enumerate(f["turns"])
             if t["finding"] == "swapped" and not fits(s["turns"][i]["code"], t["role"])}
    table = []
    for code, (name, role) in CODES.items():
        line = dict(code=code, name=name, role=role)
        for split in ("train", "test"):
            line[split] = dict(before=count(before, code, split), after=count(inside, code, split),
                               wrong=count([r for r in before if r["row"] in wrong], code, split))
        table.append(line)
        in_use = any(line[split][when] for split in ("train", "test") for when in ("before", "after"))
        if not left and in_use and line["train"]["after"] < floor:
            t = line["train"]
            held = sum(r["state"] == "held" and r["was"] == code and r["split"] == "train" and r["row"] not in wrong
                       for r in after)
            out = sum(r["state"] == "out" and r["was"] == code and r["split"] == "train" and r["row"] not in wrong
                      for r in after)
            why = [f"{n} {one if n == 1 else more}" for n, one, more in (
                (t["wrong"], "was on the wrong person", "were on the wrong person"),
                (held, "is held back until somebody judges it", "are held back until somebody judges them"),
                (out, "is left out", "are left out")) if n]
            blockers.append(dict(kind="floor", code=code, text=(
                f"“{name}” would have {t['after']} training {'example' if t['after'] == 1 else 'examples'}, under your "
                f"floor of {floor}. The old version showed {t['before']}{': ' if why else ''}{', '.join(why)}.")))
    homes = {}
    for r in inside:
        homes.setdefault(r["participant"], set()).add(r["split"])
    crossed = sorted(p for p, splits in homes.items() if len(splits) > 1)
    if crossed:
        blockers.append(dict(kind="split", text=f"{', '.join(crossed)} would be in both training and test."))
    if not inside:
        blockers.append(dict(kind="empty", text="No row is left to put in a version."))
    old = {r["row"]: r for r in before}
    same = [r for r in inside if r["row"] in old and all(r[k] == old[r["row"]][k] for k in ("speaker", "code", "text"))]
    diff = dict(before=len(before), after=len(inside), unchanged=len(same), extra=len(after) - len(before),
                speaker=sum(r["speaker"] != r["shown"] for r in inside),
                code=sum(r["code"] != r["was"] for r in inside),
                held=sum(r["state"] == "held" for r in after), out=sum(r["state"] == "out" for r in after),
                wrong=sum(r["state"] == "wrong" for r in after))
    version = None
    if not blockers:
        def content(rows, name):
            return sorted((r["row"], r["speaker"], str(r["code"])) for r in rows if r["session"] == name)

        tested = sorted({r["session"] for r in before if r["split"] == "test"})
        changed = [s for s in tested if content(before, s) != content(inside, s)]
        keep = ("row", "session", "participant", "split", "start", "end", "speaker", "text", "code", "judged")
        version = dict(id=digest(inside), parent=digest(before), tool=TOOL, test_changed=changed,
                       test_waiting=sum(r["state"] == "held" and r["split"] == "test" for r in after),
                       rows=[{k: r[k] for k in keep} for r in inside],
                       unmeasured=[r["row"] for r in inside if r["taken"]],
                       held=[dict(row=r["row"], reason=r["reason"]) for r in after if r["state"] == "held"],
                       left_out=[dict(row=r["row"], reason=r["reason"]) for r in after if r["state"] == "out"])
    order = {k: v[1] for k, v in ASK.items()}
    queue.sort(key=lambda q: (q["split"] != "train", order[q["ask"]], q["session"], q["start"]))
    return dict(blockers=blockers, table=table, diff=diff, queue=queue, version=version, rows=after)
