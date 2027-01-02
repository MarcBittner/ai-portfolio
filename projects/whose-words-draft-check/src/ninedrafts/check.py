"""The verdict on one draft sentence: pass, stop or editor, with the reason and the lines."""

import re
from dataclasses import dataclass, field, replace

from ninedrafts import find, records, words

QUOTED = re.compile(r'["“](.+?)["”]')
MINUTE = re.compile(r"\b[Aa]t (\d{1,2}:\d{2})\b")
TIMES = re.compile(r"\b(\w+) times\b|\b(twice)\b|\b(double)d?\b", re.I)
DAYS = {"monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday", "january", "february",
        "march", "april", "june", "july", "august", "september", "october", "november", "december"}
FRAMED = {"what_if": r"\b(if|would|imagin\w*|worr\w*|supposes?|lies? awake)\b", "joke": r"\bjok\w*",
          "question": r"\bask\w*"}
RANK = {"pass": 0, "editor": 1, "stop": 2}


@dataclass
class Verdict:
    state: str
    code: str
    why: str
    lines: list = field(default_factory=list)
    also: list = field(default_factory=list)  # lines the verdict rests on beside the words themselves
    figure: list = field(default_factory=list)
    minute: str | None = None
    repair: str | None = None


def clock(line):
    return f"{int(line.start) // 60}:{int(line.start) % 60:02d}"


def credited(show, text):
    """The person the sentence gives the words or the deed to: the first one it names outside the quotation."""
    outside = QUOTED.sub(" § ", text)
    spots = []
    for person in show.people:
        for name in sorted([person["name"], *person["aliases"]], key=len, reverse=True):
            for match in re.finditer(rf"\b{re.escape(name)}\b", outside, re.I):
                spots.append((match.start(), -len(name), person["name"]))
    if not spots:
        return None
    quote_at = outside.find("§")
    before = [s for s in spots if quote_at < 0 or s[0] < quote_at]
    return min(before or spots)[2]


def _mark_of(show, line_id):
    inside = [m for m in show.accepted if m["first"] <= line_id <= (m.get("last") or m["first"])]
    return min(inside, key=lambda m: (m.get("last") or m["first"]) - m["first"], default=None)


def _voice(show, speaker, owner, how, line_id):
    they = show.person(speaker)
    own = show.person(owner)
    their = {"she": "Her", "he": "His"}.get((they or {}).get("pronoun"), "Their")
    words_of = {"she": "her", "he": "his"}.get((own or {}).get("pronoun"), "their")
    first = (they or {}).get("pronoun", "they")
    mark = _mark_of(show, line_id) or {}
    if how == "read_aloud":
        tail = {"disagrees": f", and {first} disagrees", "agrees": f", and {first} agrees"}.get(mark.get("stance"), "")
        return f"{their} voice, {words_of} words: {first} was reading {owner}'s letter{tail}."
    return f"{their} voice, {words_of} words: {first} was repeating {owner}."


def _attribute(show, owner, how, quote):
    if how == "read_aloud":
        person = show.person(owner)
        title = next((a for a in person["aliases"] if a.startswith("the ")), owner)
        title = title[0].upper() + title[1:]
        return f'{title}, in a letter read on the show: "{quote}"'
    return f'{owner} said: "{quote}"'


def _occurrence(show, text, quote, who, occurrence, full_names, use_marks):
    first = occurrence.lines[0]
    if occurrence.problem:
        why = {"ellipsis_hides": "The omission mark hides a word that changes the sense, or a change of speaker.",
               "two_speakers": "Words of two people are glued into one quotation.",
               "cut_from_no": 'The quotation starts or stops inside a sentence that says "not" or "if".',
               "too_short": "These few words mean something only together with a question."}[occurrence.problem]
        return Verdict("stop", occurrence.problem, why, occurrence.lines)
    if use_marks:
        owners = {(show.line(i).owner, show.line(i).how) for i in occurrence.lines}
    else:
        owners = {(show.line(i).speaker, "own") for i in occurrence.lines}
    mark = _mark_of(show, first) if use_marks else None
    also = [x for x in ((mark or {}).get("proof_line"), (mark or {}).get("stance_line")) if x]
    if any(how == "unclear" for _, how in owners):
        return Verdict("editor", "unclear", "It is not clear whose words these are. Read the passage.",
                       occurrence.lines, also)
    if len({o for o, _ in owners}) > 1:
        return Verdict("stop", "two_owners", "Words of two people are glued into one quotation.", occurrence.lines)
    owner, how = sorted(owners, key=lambda o: o[1] == "own")[0]
    speaker = show.line(first).speaker
    result = Verdict("pass", "found", f"These words are {owner}'s, at {clock(show.line(first))}.",
                     occurrence.lines, also)
    if occurrence.question:
        asked = {w for w in words.tokens(occurrence.question) if len(w) > 4 and w != "would"}
        if not asked & set(words.tokens(QUOTED.sub(" ", text))):
            return replace(result, state="stop", code="question_missing",
                           why=f'It answers the question "{occurrence.question}?" and the draft leaves it out.')
    if not full_names:
        return result
    if not who:
        return replace(result, state="editor", code="names_nobody", why="The draft does not say whose words these are.")
    if who != owner:
        repair = _attribute(show, owner, how, quote)
        if who == speaker and how in {"read_aloud", "repeating"}:
            return replace(result, state="stop", code=how, repair=repair,
                           why=_voice(show, speaker, owner, how, first))
        return replace(result, state="stop", code="wrong_speaker", repair=repair,
                       why=f"{owner} said this at {clock(show.line(first))}, not {who}.")
    outside = QUOTED.sub(" ", text)
    if how in FRAMED and not re.search(FRAMED[how], outside, re.I):
        if how == "joke":
            return replace(result, state="editor", code="joke", why="May be a joke.")
        told = {"what_if": "It was a what-if, and the draft tells it as fact.",
                "question": "It was a question, and the draft tells it as a view."}[how]
        return replace(result, state="stop", code="told_as_fact", why=told)
    return result


def _near_repair(show, text, who, line_id, names, marks):
    """The real line in place of the invented one, offered only when it passes the same check."""
    line = show.line(line_id)
    said = line.text.rstrip()
    owner = line.owner if marks else line.speaker
    if not who or owner != who:
        return None
    candidate = _attribute(show, owner, line.how if marks else "own", said)
    return candidate if _quoted(show, candidate, names, marks, repairs=False).state == "pass" else None


def _quoted(show, text, names, marks, repairs=True):
    who = credited(show, text)
    worst = None
    for quote in QUOTED.findall(text):
        hit = find.find_quote(show, quote)
        if not hit.occurrences:
            why = {"word_left_out": "A word is left out and no omission mark says so.",
                   "joined": "Two pieces from different places are joined without a mark.",
                   "nobody_said": "Nobody said this at any minute."}[hit.problem]
            verdict = Verdict("stop", hit.problem, why, [], [])
            if hit.nearest:
                verdict.also = []
                verdict.lines = [hit.nearest]
                if repairs:
                    verdict.repair = _near_repair(show, text, who, hit.nearest, names, marks)
        else:
            options = [_occurrence(show, text, quote, who, o, names, marks) for o in hit.occurrences]
            verdict = min(options, key=lambda v: RANK[v.state])
        if worst is None or RANK[verdict.state] > RANK[worst.state]:
            worst = verdict
    said = MINUTE.search(QUOTED.sub(" ", text))
    if said and worst.state == "pass" and said[1] != clock(show.line(worst.lines[0])):
        worst.minute = clock(show.line(worst.lines[0]))
        worst.why += f" The draft said {said[1]}: the minute is repaired."
    return worst


def _figure(show, factor, cited):
    figures = [(int(w), i) for i in cited for w in words.tokens(show.line(i).text) if w.isdigit() and int(w) > 1]
    for big, one in figures:
        for small, two in figures:
            if one != two and 0.8 * factor <= big / small <= 1.25 * factor:
                return [one, two]
    return []


def _heard_numbers(show, cited):
    heard = words.tokens(" ".join(show.line(i).text for i in cited))
    # "forty, no, fourteen": the speaker took the first figure back.
    back = {i for i in range(len(heard) - 2) if heard[i].isdigit() and heard[i + 1] == "no" and heard[i + 2].isdigit()}
    return {w for i, w in enumerate(heard) if w.isdigit() and i not in back}


def _content(tokens):
    return {w.rstrip("s") for w in tokens if len(w) > 3}


def _claimed(show, text, names, marks):
    """A sentence without quotation marks: code compares what it can, the recorded judgement says the rest."""
    record = records.judgement(show, text)
    if not record:
        return Verdict("editor", "not_judged", "No recorded judgement fits the show as it reads now.")
    cited = sorted({int(i) for i in record["cited"]})
    joined = words.tokens(" ".join(show.line(i).text for i in cited))
    proof = words.tokens(record.get("words", ""))
    why = record.get("why", "")
    result = Verdict("pass", "judged", why, cited)
    if record["verdict"] != "unfair" and (len(proof) < 2 or not words.run(joined, proof)):
        return replace(result, state="editor", code="proof_missing",
                       why="The words the judgement cites do not stand in those lines.")
    if not cited:
        return replace(result, state="stop" if record["verdict"] == "unfair" else "editor", code="judge")
    who = credited(show, text)
    if marks:
        hows = {show.line(i).how for i in cited}
        if "unclear" in hows:
            return replace(result, state="editor", code="unclear", why="It is not clear whose words these lines are.")
        if "joke" in hows and not re.search(FRAMED["joke"], text, re.I):
            mark = next(m for m in (_mark_of(show, i) for i in cited) if m and m["how"] == "joke")
            passage = list(range(mark["first"], mark["last"] + 1))
            return replace(result, state="editor", code="joke", why="May be a joke.", also=passage)
    said = words.tokens(text)
    factor = TIMES.search(text)
    skip = set()
    if factor:
        counted = words.tokens(factor[1] or "")
        amount = int(counted[0]) if counted and counted[0].isdigit() else 2 if factor[2] or factor[3] else 0
        if amount > 1:
            result.figure = _figure(show, amount, cited)
            skip.add(str(amount))
            if not result.figure:
                heard = " and ".join(sorted(_heard_numbers(show, cited), key=int))
                return replace(result, state="stop", code="figure",
                               why=f"A figure worked out from two lines no longer holds: the lines say {heard}.")
    wanted = {w for w in said if w.isdigit() and int(w) > 1} - skip
    missing = wanted - _heard_numbers(show, cited)
    if missing:
        return replace(result, state="stop", code="number",
                       why=f"The number {sorted(missing)[0]} is not what was said in these lines.")
    days = {w.rstrip("s") for w in said if w.rstrip("s") in DAYS} - {w.rstrip("s") for w in joined}
    if days:
        return replace(result, state="stop", code="day", why=f"These lines do not name {sorted(days)[0].title()}.")
    if "will" in said and "will" not in joined and {"may", "might"} & set(joined):
        return replace(result, state="stop", code="may_will", why='The show said "may", the draft says "will".')
    if marks:
        hows = {show.line(i).how for i in cited}
        if hows == {"what_if"} and not re.search(FRAMED["what_if"], text, re.I):
            return replace(result, state="stop", code="told_as_fact",
                           why="It was a what-if, and the draft tells it as fact.")
    if names:
        owners = {show.line(i).owner if marks else show.line(i).speaker for i in cited}
        mentioned = False
        heard = " ".join(show.line(i).text for i in cited).lower()
        if who:
            mentioned = any(re.search(rf"\b{re.escape(n.lower())}\b", heard)
                            for n in [who, *show.person(who)["aliases"]])
        if who and who not in owners and not mentioned:
            return replace(result, state="stop", code="wrong_speaker",
                           why=f"These words are {' and '.join(sorted(owners))}'s, not {who}'s.")
        if marks and not who and not owners & {show.line(i).speaker for i in cited}:
            return replace(result, state="stop", code="read_aloud",
                           why="These are words read or repeated, and the draft states them as fact.")
    if record["verdict"] == "fair":
        shared = _content(said) & _content(proof)
        if len(shared) >= 3 and any(map(words.is_negator, said)) != any(map(words.is_negator, proof)):
            return replace(result, state="editor", code="not", why='One says "not" and the other does not.')
        return result
    state = "stop" if record["verdict"] == "unfair" else "editor"
    return replace(result, state=state, code="judge")


def judge(show, text, method="whose"):
    """method: "words" (the words are there), "name" (and the speaker fits), "whose" (and whose words they are)."""
    names, marks = method != "words", method == "whose"
    if QUOTED.search(text):
        return _quoted(show, text, names, marks)
    return _claimed(show, text, names, marks)
