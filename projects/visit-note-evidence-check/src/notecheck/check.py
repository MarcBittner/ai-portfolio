import re

from notecheck.terms import REPORTABLE, TERMS

SECTIONS = {"S": "Subjective", "O": "Objective", "A": "Assessment", "P": "Plan"}
_SMALL = ("zero one two three four five six seven eight nine ten eleven twelve "
          "thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty")
_WORDS = {w: i for i, w in enumerate(_SMALL.split())}
_WORDS.update(thirty=30, forty=40, fifty=50, sixty=60, seventy=70, eighty=80, ninety=90)
_UNITS = {"mg": "mg", "milligram": "mg", "milligrams": "mg", "day": "days", "days": "days", "week": "weeks",
          "weeks": "weeks", "month": "months", "months": "months", "puff": "puffs", "puffs": "puffs",
          "percent": "%", "%": "%"}
_NEG = re.compile(r"\b(no|not|never|denies|denied|without|negative for|don't|doesn't|haven't|hasn't|didn't|nope)\b")
_YES = re.compile(r"^\W*(yes|yeah|yep|i do|i have|sometimes|a little|a bit)\b")
_ASKS = re.compile(r"^(?:and |so )?(any|do|does|did|are|is|have|has|can)\b")
_TIME = {"days", "weeks", "months"}
_NO = re.compile(r"^\W*(no|nope|not really|none|never)\b")


def _digits(text: str) -> str:
    t = text.lower().replace("’", "'")
    t = re.sub(r"\b(" + "|".join(_WORDS) + r")\b", lambda m: str(_WORDS[m[1]]), t)
    t = re.sub(r"\b([2-9]0)[- ]([1-9])\b", lambda m: str(int(m[1]) + int(m[2])), t)
    t = re.sub(r"\b(\d{2,3}) over (\d{2,3})\b", r"\1/\2", t)
    t = re.sub(r"\b(once|1 time)\b(?= (a day|daily|per day))|\bonce daily\b", "1 per-day", t)
    t = re.sub(r"\btype [12]\b", "type", t)
    return re.sub(r"\b(twice|2 times)\b(?= (a day|daily|per day))|\btwice daily\b", "2 per-day", t)


def quantities(text: str) -> list[tuple[str, str]]:
    out = []
    for m in re.finditer(r"(?<![a-z\d./])(\d+/\d+|\d+(?:\.\d+)?)(?![\d])\s*(%|per-day|[a-z]+)?", _digits(text)):
        unit = m[2] or ""
        unit = "blood pressure" if "/" in m[1] else unit if unit == "per-day" else _UNITS.get(unit, "")
        out.append((m[1], unit))
    return out


def show(q: tuple[str, str]) -> str:
    value, unit = q
    if unit == "per-day":
        return {"1": "once a day", "2": "twice a day"}.get(value, f"{value} times a day")
    return value if unit in ("", "blood pressure") else f"{value}{'' if unit == '%' else ' '}{unit}"


def mentions(clause: str) -> dict[str, bool]:
    """Terms in one clause, each True (said to be there) or False (denied)."""
    out = {}
    for name, (_, pattern, _code) in TERMS.items():
        m = re.search(r"\b(?:" + pattern + r")\b", clause)
        if m:
            out[name] = not _NEG.search(clause[: m.start()])
    return out


def _clauses(text: str, commas: bool) -> list[str]:
    cut = r"(?<=[.?!;])\s+|\bbut\b|\bhowever\b" + (r"|,(?=\s*(?:i|my|and i|the|it)\b)" if commas else "")
    return [c.strip() for c in re.split(cut, text.lower().replace("’", "'")) if c.strip()]


def read_transcript(turns: list[dict]) -> list[dict]:
    """Adds to each turn the terms it states, with yes/no taken from the answer to a question."""
    facts = [{"n": i + 1, "who": t["who"], "text": t["text"], "terms": {}, "asked": {},
              "quantities": quantities(t["text"])} for i, t in enumerate(turns)]
    pending: dict[str, bool] = {}
    for f in facts:
        low = f["text"].lower().replace("’", "'").strip()
        if pending:
            if _NO.search(low):
                f["terms"].update({k: False for k in pending})
            elif _YES.search(low):
                f["terms"].update({k: True for k in pending})
            pending = {}
        for c in _clauses(f["text"], True):
            if c.endswith("?") and _ASKS.search(c):
                pending.update(mentions(c))
                f["asked"].update(mentions(c))
            else:
                f["terms"].update(mentions(c))
    return facts


def check_line(text: str, facts: list[dict]) -> dict:
    said: dict[str, bool] = {}
    turns_for: dict[str, list[int]] = {}
    for f in facts:
        for name, there in f["terms"].items():
            said[name] = there
            turns_for.setdefault(name, []).append(f["n"])
    claims: dict[str, bool] = {}
    for c in _clauses(text, False):
        claims.update(mentions(c))
    qs = quantities(text)
    problems, cites = [], set()
    for name, there in claims.items():
        if name not in said:
            problems.append({"kind": "not said", "text": f"{name}: nothing in the visit supports this"})
            continue
        cites.update(turns_for[name])
        if said[name] != there:
            heard = "it is there" if said[name] else "it is not"
            problems.append({"kind": "opposite", "text": f"{name}: the visit says {heard}"})
    near = {m for n in cites for m in (n - 1, n, n + 1)}
    pool = [f for f in facts if f["n"] in near] if cites else facts
    for q in qs:
        hits = [f["n"] for f in pool if q in f["quantities"] or (not q[1] and q[0] in [v for v, _ in f["quantities"]])]
        if hits:
            cites.update(hits)
            continue
        other = [(f["n"], x) for f in pool for x in f["quantities"] if q[1] and (x[1] == q[1] or {x[1], q[1]} <= _TIME)]
        if other:
            cites.add(other[-1][0])
            problems.append({"kind": "number", "text": f"note says {show(q)}, the visit says {show(other[-1][1])}"})
        else:
            problems.append({"kind": "number", "text": f"{show(q)} was not said in the visit"})
    status = "flag" if problems else "ok" if claims or qs else "unchecked"
    if status == "unchecked":
        problems = [{"kind": "cannot check", "text": "no term or number the checks know: read it yourself"}]
    return {"status": status, "problems": problems, "turns": sorted(cites), "terms": claims}


def left_out(texts: list[str], facts: list[dict]) -> list[dict]:
    in_note = {name for t in texts for c in _clauses(t, False) for name in mentions(c)}
    said: dict[str, tuple[bool, int]] = {}
    for f in facts:
        for name, there in f["terms"].items():
            said[name] = (there, f["n"])
    return [{"term": name, "turn": n, "kind": TERMS[name][0]} for name, (there, n) in said.items()
            if there and TERMS[name][0] in REPORTABLE and name not in in_note]


def codes(lines: list[dict]) -> list[dict]:
    """Billing codes from Assessment lines only; a code is held until its line passes or a person keeps it."""
    out = {}
    for ln in lines:
        if ln["section"] != "A":
            continue
        ready = ln["status"] == "ok" or bool(ln.get("reason"))
        for name, there in ln["terms"].items():
            code = TERMS[name][2]
            if there and code:
                out[code] = {"code": code, "term": name, "ready": ready or out.get(code, {}).get("ready", False)}
    return list(out.values())


def review(turns: list[dict], lines: list[dict], dismissed: list[str]) -> dict:
    facts = read_transcript(turns)
    checked = [{**ln, **check_line(ln["text"], facts)} for ln in lines]
    missing = [m for m in left_out([ln["text"] for ln in lines], facts) if m["term"] not in dismissed]
    open_lines = [i for i, ln in enumerate(checked) if ln["status"] != "ok" and not ln.get("reason", "").strip()]
    return {"lines": checked, "left_out": missing, "codes": codes(checked), "open_lines": open_lines,
            "can_sign": bool(checked) and not open_lines and not missing}
