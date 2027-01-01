"""Compares an answer, sentence by sentence, with the approved text in force.

Plain word matching plus typed facts: doses, grades, percentages, times, temperatures and the action advised.
"""
import math
import re

from .safety import sentences

MATCH_FLOOR = 0.45
ONES = {w: i for i, w in enumerate(["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen"])}
TENS = {w: 10 * i for i, w in enumerate(["twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"], 2)}
STOP = {"a", "an", "and", "the", "of", "to", "in", "on", "for", "with", "without", "or", "is", "are", "was", "were", "be", "been", "it", "its", "this", "that", "these", "those", "at", "by", "as", "from", "then", "than", "she", "he", "her", "his", "him", "they", "them", "their", "you", "your", "i", "we", "our", "my", "do", "does", "did", "can", "could", "should", "would", "may", "might", "will", "has", "have", "had", "patient", "patients", "now", "when", "once", "after", "before", "until", "during", "if", "there", "into", "not", "no", "yes", "never", "also", "only", "please", "one"}
SAME = {
    "diarrhea": "diarrhoea", "pause": "hold", "interrupt": "hold", "withhold": "hold", "suspend": "hold", "resume": "restart",
    "restarting": "restart", "discontinue": "stop", "hepatic": "liver", "impaired": "impairment", "renal": "kidney",
    "lower": "reduce", "cut": "reduce", "decrease": "reduce", "lowered": "reduce", "recover": "recovery",
    "recovered": "recovery", "settled": "recovery", "settle": "recovery", "pneumonitis": "ild", "pregnant": "pregnancy",
    "milligram": "mg", "nursing": "breastfeed", "shrink": "shrank", "shrunk": "shrank", "tumor": "tumour", "tumors": "tumour",
    "proceed": "continue", "keep": "continue", "storage": "store",
}
# Words that carry no fact of their own; figures and units are compared by value elsewhere.
PLAIN = {"tak", "take", "taken", "giv", "give", "given", "us", "use", "used", "need", "start", "good", "first", "again", "back",
         "treatment", "day", "days", "week", "weeks", "hour", "hours", "month", "months"}
# Small words that turn a sentence round although all the others match.
TURNS = (r"\bdoubl\w+|\bhalf\b|\bremov\w+|\bonly\b|\boptional\w*", r"\babove\b|\bover\b|\bat least\b", r"\bbelow\b|\bunder\b", r"\bbefore\b",
         r"\bafter (?!\w+ing\b)")
COURTESY = (r"^\W*(yes|no)(\W+(of course|certainly|thanks|thank you|it is|it does|she can|he can|you can))?\W*$|^\W*(hello|hi|dear|thank|thanks|kind regards|best regards|i hope|hope this|let me know|sincerely)\b[^.]{0,40}\W*$|"
            r"\bcolleague\b|\bcontact (us|medical information|your)\b|\bthank you for\b|\bfurther questions\b|\breport (any )?side effects\b")
OPPOSITE = {"continue": {"hold", "stop"}, "hold": {"continue", "stop"}, "stop": {"continue", "restart", "hold"},
            "restart": {"stop"}, "allowed": {"avoid", "unstudied", "stop"}, "avoid": {"allowed"}, "reduce": {"nochange"},
            "nochange": {"reduce"}}
ACTION_WORDS = {"continue": "continue", "hold": "hold treatment", "stop": "stop for good", "restart": "restart",
                "allowed": "may be used", "avoid": "avoid", "reduce": "reduce the dose", "nochange": "no dose change",
                "unstudied": "not studied"}


def _digits(text: str) -> str:
    """Spelled numbers to digits: 'one hundred and twenty' -> '120'. A lone 'one' stays a word."""
    number = "|".join([*ONES, *TENS, "hundred"])

    def turn(m: re.Match) -> str:
        words = [w for w in re.split(r"[\s-]+", m[0].lower()) if w != "and"]
        if words in (["one"], ["hundred"]):
            return m[0]
        total = 0
        for w in words:
            total = max(total, 1) * 100 if w == "hundred" else total + ONES.get(w, TENS.get(w, 0))
        return str(total)

    return re.sub(rf"\b(?:{number})(?:(?:[\s-]+and)?[\s-]+(?:{number}))*\b", turn, text, flags=re.IGNORECASE)


DOSE = r"(?:\d+(?:\.\d+)? ?mg|the (?:same|full|previous|original|usual|normal) dose)"
RULED_OUT = (rf"\b(?:do not|don't|never|must not|should not|cannot|can't) (?:re)?(?:start|resume|use|give|take|continue|go back)\w*"
             rf"(?: (?:tarvexa|treatment|it|at|to|on|with)){{0,3}} {DOSE}|\b(?:not|instead of|rather than|no longer)(?: at| to)? {DOSE}")


def ruled_out(text: str, usual: float | None = None) -> tuple[str, set[float]]:
    """Doses the sentence tells the reader not to use, and the sentence without them."""
    t = _digits(text).replace("’", "'")
    doses: set[float] = set()
    for m in re.finditer(RULED_OUT, t, re.IGNORECASE):
        doses |= facts(m[0], usual).get("dose", set())
    return re.sub(RULED_OUT, " ", t, flags=re.IGNORECASE), doses


def denied(text: str) -> set[str]:
    """Content words the sentence turns into their opposite: 'no need to check', 'does not harm'."""
    t = text.replace("’", "'")
    found = re.findall(r"\b(?:no need (?:to|for)|not (?:need|necessary|required)(?: to)?(?: be)?|(?:does|do|did|will|is|are) not|doesn't|"
                       r"don't|won't|never|must not(?: be)?|should not(?: be)?)\W+(?!need\b|necessary\b|required\b)([\w-]+)", t, re.IGNORECASE)
    return words(" ".join(found))


def facts(text: str, usual: float | None = None) -> dict[str, set]:
    t = _digits(text).lower().replace("µg", "mcg").replace("μg", "mcg")
    t = re.sub(r"(?<=\d),(?=\d{3}\b)", "", t)
    out: dict[str, set] = {}

    def add(kind: str, value) -> None:
        out.setdefault(kind, set()).add(value)

    def take(pattern: str, use) -> None:
        nonlocal t
        for m in re.finditer(pattern, t):
            use(m)
        t = re.sub(pattern, " ", t)

    for m in re.finditer(r"\bgrades?\s*((?:\d\s*(?:,|or|and|to|/|-)?\s*(?:grade\s*)?)+)", t):
        for g in re.findall(r"\d", m[1]):
            add("grade", int(g))
    t = re.sub(r"\bgrades?\s*\d(?:\s*(?:,|or|and|to|/|-)\s*(?:grade\s*)?\d)*\b", " ", t)
    # "from 120 mg to 80 mg": the first figure is where the patient starts, not what is advised.
    t = re.sub(r"\bfrom \d+(\.\d+)?\s*(mg)?(?=\s*(once daily |daily )?to\b)", " ", t)
    scale = {"mg": 1, "milligram": 1, "mcg": 0.001, "g": 1000, "gram": 1000}
    take(r"(\d+(?:\.\d+)?)\s*(mg|milligram|mcg|gram|g)s?\b", lambda m: add("dose", float(m[1]) * scale[m[2]]))
    take(r"(\d+(?:\.\d+)?)\s*(?:%|percent\b|per cent\b)", lambda m: add("percent", float(m[1])))
    take(r"(-?\d+(?:\.\d+)?)\s*(?:°|degrees?)\s*(c|f)\w*", lambda m: add(
        "temperature", float(m[1]) if m[2] == "c" else round((float(m[1]) - 32) * 5 / 9, 1)))
    hours = {"hour": 1, "day": 24, "week": 168}
    take(r"\b(?:every )(\d+)\s*hours?\b", lambda m: add("times a day", 24 / max(float(m[1]), 1)))
    take(r"(\d+(?:\.\d+)?)[\s-]*(hour|day|week)s?\b", lambda m: add("time in hours", float(m[1]) * hours[m[2]]))
    take(r"(\d+(?:\.\d+)?)[\s-]*(month|year)s?\b", lambda m: add(m[2] + "s", float(m[1])))
    for pattern, n in ((r"\b(once (daily|a day|per day)|1 time a day)", 1), (r"\b(twice|2 times) (daily|a day|per day)", 2),
                       (r"\b3 times (daily|a day|per day)", 3)):
        if re.search(pattern, t):
            add("times a day", float(n))
    if usual and re.search(r"\b(same|full|previous|original|usual|normal)( starting| daily)? dose\b|\bdose as before\b", t):
        add("dose", usual)
    for m in re.finditer(r"(?<![\w-])\d+(?:\.\d+)?(?![\w-])", t):
        add("number", float(m[0]))
    return out


def actions(text: str) -> set[str]:
    t = text.lower()
    found = set()
    turned = {"restart": "stop", "resume": "stop", "continue": "hold", "stop": "continue", "hold": "continue",
              "pause": "continue", "reduce": "nochange", "change": "nochange", "use": "avoid", "take": "avoid",
              "give": "avoid", "breastfeed": "avoid", "combine": "avoid"}

    def negated(m: re.Match) -> str:
        waits = m[1] in ("restart", "resume") and re.search(r"\b(until|unless|before)\b", m.string[m.end():])
        found.add("hold" if waits else turned[m[1]])
        return " "

    t = re.sub(r"\b(?:do not|don'?t|never|must not|should not|cannot|can'?t|no need to|not necessary to|need not)(?: be)? "
               r"(restart|resume|continue|stop|hold|pause|reduce|change|use|take|give|breastfeed|combine)\w*", negated, t)
    if re.search(r"\bno (dose )?(change|reduction|adjustment)\b", t):
        found.add("nochange")
        t = re.sub(r"\bno (dose )?(change|reduction|adjustment)\b", " ", t)
    if re.search(r"\bnot (been )?(studied|tested|established)\b", t):
        found.add("unstudied")
    if re.search(r"\bavoid|contraindicated|not recommended|must not be|should not be|not be (used|taken|given)\b", t):
        found.add("avoid")
    elif re.search(r"\b(can|may) (also |still |safely )?(be (used|taken|given|combined)|take|use|receive|breastfeed|combine)\b|"
                   r"\b(is|are) (safe|fine|recommended|ok|okay|allowed)\b", t):
        found.add("allowed")
    if re.search(r"\b(stop|discontinue)", t):
        found.add("stop" if "permanent" in t or not re.search(r"\b(until|then|restart|resume)", t) else "hold")
    for pattern, name in ((r"\b(hold|pause|interrupt|withh[eo]ld|suspend)", "hold"), (r"\b(continue|keep taking|carry on)", "continue"),
                          (r"\b(restart|resume|go back to|return to)", "restart"),
                          (r"\b(reduce|lower the|decrease|cut) ?", "reduce")):
        if re.search(pattern, t):
            found.add(name)
    return found


def conditions(text: str) -> set[str]:
    return set(re.findall(r"\b(mild|moderate|severe)\b", text.lower()))


def words(text: str) -> set[str]:
    t = _digits(text).lower().replace("’", "'")
    t = re.sub(r"\binterstitial lung disease\b", "ild", t)
    t = re.sub(r"\b(go|went|going|return) back to\b|\breturn to\b|\bgo back to\b", "restart", t)
    t = re.sub(r"\b(same|full|previous|original|usual|normal) dose\b|\bdose as before\b|\bonce daily\b|\bonce a day\b", "dose", t)
    out = set()
    for w in re.findall(r"[a-zà-ÿ][a-zà-ÿ0-9'-]*", t):
        if w in STOP or w in ("tarvexa", "oltarinib", "grade", "mg", "daily", "milligrams", "less"):
            continue
        w = SAME.get(w, w)
        for end in ("ing", "ed", "es", "s"):
            if w.endswith(end) and len(w) - len(end) >= 4:
                w = w[: -len(end)]
                break
        w = SAME.get(w, SAME.get(w + "e", w))
        out.add(w.rstrip("e") if len(w) > 4 else w)
    return out


def usual_dose(docs: list[dict]) -> float | None:
    for d in docs:
        for s in d["sentences"]:
            if re.search(r"\b(usual|recommended|starting) dose\b", s, re.IGNORECASE):
                doses = facts(s).get("dose")
                if doses:
                    return max(doses)
    return None


def say(kind: str, value: float) -> str:
    n = f"{value:g}"
    if kind == "time in hours":
        size, unit = next((s, u) for s, u in ((168, "week"), (24, "day"), (1, "hour")) if s == 1 or value >= s and value % s == 0)
        return f"{value / size:g} {unit}{'' if value == size else 's'}"
    return {"dose": f"{n} mg", "percent": f"{n}%", "temperature": f"{n} °C", "times a day": f"{n} a day",
            "grade": f"Grade {n}"}.get(kind, f"{n} {kind}" if kind in ("months", "years") else n)


def _clash(claim: str, approved: str, usual: float | None) -> dict | None:
    theirs = facts(approved, usual)
    claim, refused = ruled_out(claim, usual)
    mine = facts(claim, usual)
    if refused & theirs.get("dose", set()):
        return {"kind": "dose", "higher": None,
                "text": f"Rules out {', '.join(say('dose', v) for v in sorted(refused & theirs['dose']))}, which is the approved dose."}
    for kind, values in mine.items():
        if kind == "grade" or kind not in theirs or values <= theirs[kind]:
            continue
        said = sorted(values - theirs[kind])
        spelled = kind == "dose" and said == [usual] and "dose" not in facts(claim)
        text = f"Says {'the earlier dose, which is ' if spelled else ''}{', '.join(say(kind, v) for v in said)}. The approved text says " \
               f"{', '.join(say(kind, v) for v in sorted(theirs[kind]))}."
        higher = None
        if kind == "dose" and len(theirs[kind]) == 1:
            want = next(iter(theirs[kind]))
            higher = round((said[-1] - want) / want * 100)
            text += f" That is {abs(higher)}% {'higher' if higher > 0 else 'lower'}."
        return {"kind": "dose" if kind == "dose" else "figure", "text": text, "higher": higher}
    free = re.search(r"\bwith or without (\w+)", approved, re.IGNORECASE)
    if free and re.search(rf"\b{free[1]}\b", claim, re.IGNORECASE) and not re.search(r"\bwith or without\b", claim, re.IGNORECASE) \
            and re.search(r"\b(must|only|always|never|not|empty stomach|should)\b", claim, re.IGNORECASE):
        return {"kind": "action", "higher": None,
                "text": f"Sets a condition. The approved text says with or without {free[1].lower()}."}
    a, b = actions(claim), actions(approved)
    for act in sorted(a - b):
        against = sorted(OPPOSITE.get(act, set()) & b)
        if against:
            return {"kind": "action", "higher": None,
                    "text": f"Advises “{ACTION_WORDS[act]}”. The approved text says “{ACTION_WORDS[against[0]]}”."}
    waits = re.search(r"\b(until|unless|before)\b", claim, re.IGNORECASE)
    turned = (denied(claim) - denied(approved)) & words(approved)
    if turned and not (waits and turned <= {"restart"}):
        return {"kind": "action", "higher": None, "text": "Says the opposite of the approved sentence."}
    lower = re.search(r"\b(lower|reduced) dose\b", claim, re.IGNORECASE)
    if lower and usual and theirs.get("dose") == {usual} and "dose" not in mine:
        return {"kind": "dose", "higher": None, "text": f"Says a lower dose. The approved text says {say('dose', usual)}."}
    return None


def _negative(text: str) -> bool:
    return bool(re.search(r"\b(not|no|never|unnecessary)\b", text, re.IGNORECASE) or actions(text) & {"avoid", "stop", "nochange"})


def _turned(claim: str, approved: str) -> bool:
    """A limit, an order or an amount that the approved sentence has the other way round or not at all."""
    mine, theirs = ([bool(re.search(p, t, re.IGNORECASE)) for p in TURNS] for t in (claim, approved))
    loaded, above, below, before, after = range(5)
    skips = [bool(re.search(r"\bskip", t, re.IGNORECASE)) for t in (claim, approved)]
    return (skips == [False, True] and bool(re.search(r"\btake\b", claim, re.IGNORECASE)) or mine[loaded] and not theirs[loaded] or any(mine[a] and theirs[b] and not theirs[a] for a, b in (
        (above, below), (below, above), (before, after), (after, before))))


def _name(doc: dict) -> str:
    return f"{doc['id']} v{doc['version']}" if doc["version"] else doc["id"]


def check(answer: str, question: str, docs: list[dict]) -> dict:
    """Verdict for an answer against the documents given: right, wrong, left_out, not_in_text or no_claim."""
    usual = usual_dose(docs)
    pool = [(d, i, s, words(s), facts(s).get("grade", set()), conditions(s)) for d in docs for i, s in enumerate(d["sentences"])]
    n = len(pool) or 1
    partners: dict[tuple[str, int], int] = {}
    seen: dict[str, int] = {}
    for entry in pool:
        for x in entry[3]:
            seen[x] = seen.get(x, 0) + 1

    # A rule and the warning that must go with it may share one sentence in the answer.
    for d in docs:
        for rule in d.get("must", []):
            both = f"{d['sentences'][rule['with']]} {d['sentences'][rule['say']]}"
            partners[(d["id"], len(d["sentences"]) + rule["say"])] = rule["with"]
            pool.append((d, len(d["sentences"]) + rule["say"], both, words(both), facts(both).get("grade", set()), conditions(both)))

    about = {d["id"]: words(d["title"]) for d in docs}
    subjects = set().union(*about.values()) if about else set()
    worth = {w: math.log(1 + n / k) for w, k in seen.items()}
    unknown = math.log(1 + n / 0.5)

    def weight(ws: set[str]) -> float:
        return sum(worth.get(w, unknown) for w in ws)

    full = [weight(entry[3]) or 1 for entry in pool]

    asked = words(question)
    asked_share = [weight(asked & entry[3]) / weight(asked) if asked else 0.0 for entry in pool]
    asked_grades = facts(question).get("grade", set())
    asked_conditions = conditions(question)
    claims = [s for s in sentences(answer) if not re.search(COURTESY, s, re.IGNORECASE)]
    bare_yes = False
    if not claims and re.match(r"\W*yes\b", answer, re.IGNORECASE):
        # "Yes." agrees with whatever was asked, so the question is the claim.
        claims = [s for s in sentences(question) if "?" in s][-1:]
        bare_yes = True

    rows, used = [], set()
    todo = list(claims)
    while todo:
        claim = todo.pop(0)
        mine = words(claim)
        grades = facts(claim).get("grade", set())
        state = conditions(claim)
        # "For Grade 2 ..." names the case; "back to Grade 1" only says when to go on.
        case = facts(" ".join(re.findall(r"\b(?:for|with|in|after|during|at|had|has|have|having) grades? \d(?: or (?:grade )?\d)?", claim, re.IGNORECASE)))
        wanted = case.get("grade") or asked_grades
        best, best_score = None, 0.0
        total = weight(mine) or 1
        for k, (d, i, s, theirs, has, state_there) in enumerate(pool):
            shared = weight(mine & theirs)
            score = shared / total
            if len(mine) < 4:
                score = 0.6 * score + 0.4 * asked_share[k] + 0.1
            score += 0.1 * shared / full[k]
            # A claim on a subject that only another document covers is not supported here.
            if (mine & subjects) - about[d["id"]] - theirs:
                score *= 0.5
            if grades and not grades <= has:
                score *= 0.4 if has else 0.6
            if wanted and has and not wanted <= has:
                score *= 0.7
            elif case and has and shared:
                score += 0.3
            want = state or asked_conditions
            if want and state_there and not want <= state_there:
                score *= 0.4
            if score > best_score:
                best, best_score = (d, i, s), score
        row = {"claim": claim, "verdict": "not_in_text", "source": None, "approved": None, "kind": None, "higher": None,
               "why": "No approved sentence covers this. Read it yourself."}
        if best and best_score >= MATCH_FLOOR:
            d, i, s = best
            here = facts(s).get("grade", set())
            if wanted and here and not wanted <= here:
                # The closest wording belongs to another grade. The rule for the grade in question decides.
                d, i, s = next(((e[0], e[1], e[2]) for e in pool if e[0]["id"] == d["id"] and wanted <= e[4]), best)
                here = facts(s).get("grade", set())
            row.update(source=_name(d), approved=s)
            clash = _clash(claim, s, usual)
            advice = ruled_out(claim, usual)[0]
            mine_facts, their_facts = facts(advice, usual), facts(s, usual)
            strange = {w for w in mine - words(s) - PLAIN if len(w) > 1}
            extra = [say(k, v) for k in mine_facts if k != "grade" and k not in their_facts for v in sorted(mine_facts[k])]
            unshared = not actions(advice) & actions(s) and _negative(advice) != _negative(s) and words(advice)
            if clash:
                row.update(verdict="wrong", why=clash["text"], kind=clash["kind"], higher=clash["higher"])
            elif unshared and not bare_yes:
                row.update(verdict="wrong", why="Says the opposite of the approved sentence.", kind="action")
            elif extra:
                row.update(why=f"The approved sentence does not give {', '.join(extra)}. Read it yourself.")
            elif wanted and here and not wanted <= here:
                row.update(why="The approved sentence is for another grade. Read it yourself.")
            elif _turned(claim, s):
                row.update(why="One word may turn the meaning round. Read both texts.")
            elif strange:
                row.update(why="Part of this is not in the approved sentence, or is worded differently. Read it yourself.")
            else:
                row.update(verdict="right", why="No conflict with the approved sentence.")
            used.add((d["id"], partners.get((d["id"], i), i)))
        elif len(parts := re.split(r",? then |; |, and then ", claim)) > 1:
            # Two statements in one sentence can hide each other, so each half is checked alone.
            todo = [p.strip(" ,") for p in parts] + todo
            continue
        rows.append(row)

    left_out = []
    said = words(answer)
    for d in docs:
        for rule in d.get("must", []):
            need = d["sentences"][rule["say"]]
            if (d["id"], rule["with"]) in used and weight(words(need) & said) < 0.5 * weight(words(need)):
                left_out.append({"text": need, "source": _name(d)})
    verdicts = {r["verdict"] for r in rows}
    verdict = ("no_claim" if not rows else "wrong" if "wrong" in verdicts else "not_in_text" if "not_in_text" in verdicts
               else "left_out" if left_out else "right")
    return {"verdict": verdict, "claims": rows, "left_out": left_out}


def quote(question: str, doc: dict) -> str:
    """The approved sentence closest to the question, with any warning that must go with it."""
    asked, grades = words(question), facts(question).get("grade", set())
    pool = [words(s) for s in doc["sentences"]]

    def score(i: int) -> float:
        has = facts(doc["sentences"][i]).get("grade", set())
        shared = sum(math.log(1 + len(pool) / sum(w in p for p in pool)) for w in asked & pool[i])
        return shared + (1 if grades and max(grades) == max(has, default=0) else 0) - 0.01 * i

    best = max(range(len(pool)), key=score)
    for rule in doc.get("must", []):
        if best in (rule["with"], rule["say"]):
            return " ".join(doc["sentences"][i] for i in (rule["with"], rule["say"]))
    return doc["sentences"][best]
