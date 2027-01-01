"""The rules that pick the evidence for a question, or say that the code does not say."""

import re

STOPWORDS = frozenset("""
a an and any are as at be by do does each every for from have how if in is it may me my must no not of on
one or than the there to what who will with your can big far much many district zone lot
""".split())  # noqa: SIM905 - a word list reads better as text
BARS = {"two": 2, "one": 1}
NOT_SAID = "This code does not say."


def stems(text: str) -> set[str]:
    found = set()
    for word in re.findall(r"[a-z]+", text.lower()):
        if word in STOPWORDS or len(word) < 3:
            continue
        for ending in ("ing", "er", "ed", "s"):
            if word.endswith(ending) and len(word) - len(ending) >= 3:
                word = word[: -len(ending)]
                break
        found.add(word)
    return found


def expand(question: str, synonyms: list[str]) -> str:
    low = question.lower()
    extra = []
    for pair in synonyms:
        left, right = pair.split("=", 1)
        for here, there in ((left, right), (right, left)):
            if re.search(rf"\b{re.escape(here)}s?\b", low):
                extra.append(there)
    return " ".join([question, *extra])


def _names_district(text: str, code: str, aliases: list[str]) -> bool:
    if re.search(rf"(?<![\w-]){re.escape(code)}(?![\w-])", text):
        return True
    return any(alias in text.lower() for alias in aliases)


def districts_in(text: str, districts: dict) -> list[str]:
    return [code for code, aliases in districts.items() if _names_district(text, code, aliases)]


def unknown_district(question: str, districts: dict) -> str | None:
    for _, code in re.findall(r"\b([Dd]istrict|[Zz]one)\s+([A-Z][A-Z0-9-]*)\b", question):
        if code not in districts:
            return code
    return None


def lot_in(question: str) -> str | None:
    match = re.search(r"\blot\s+(\d+)\b", question, re.IGNORECASE)
    return match.group(1) if match else None


def _sentences(body: str, heading: str) -> list[str]:
    text = " ".join(line for line in body.splitlines() if not line.startswith("|") and line != heading)
    return [s.strip() for s in re.split(r"(?<=\.)\s+", text) if s.strip()]


def _cells(line: str) -> list[str]:
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def _from_table(body: str, district: str, wanted: set[str], units: str):
    lines = [line for line in body.splitlines() if line.startswith("|") and line.endswith("|")]
    header = next((line for line in lines if not any(c.isdigit() for c in _cells(line)[-1])), None)
    row = next((line for line in lines if _cells(line)[0] == district), None)
    if not header or not row or len(_cells(header)) != len(_cells(row)):
        return None
    for column, value in zip(_cells(header)[1:], _cells(row)[1:]):
        # "yard" heads every column, so only the word that tells columns apart counts.
        if (stems(column) - stems("yard")) & wanted:
            answer = f"In district {district} the {column.lower()} is {value} {units}."
            return answer, f"{header}\n{row}"
    return None


def find_evidence(question: str, city, pieces: list[dict], synonyms: list[str], bar: int, lot_district=None):
    """The best sentence or table row in the pieces found, or a refusal with its reason."""
    low = question.lower()
    if any(topic in low for topic in city.blocked):
        return {"refused": "This city's file says the assistant may not answer this."}
    other = unknown_district(question, city.districts)
    if other:
        return {"refused": f"{city.name} has no district {other}."}
    if lot_in(question) and not lot_district:
        return {"refused": f"That lot is not on {city.name}'s district map."}

    asked = districts_in(question, city.districts)
    district = lot_district or (asked[0] if asked else None)
    names = " ".join([*city.districts, *(a for aliases in city.districts.values() for a in aliases)])
    wanted = stems(expand(question, synonyms)) - stems(names)
    needs_number = bool(re.match(r"(how (far|tall|big|large|many|much))|what is", low))

    best = None
    for place, piece in enumerate(pieces):
        candidates = []
        if district:
            hit = _from_table(piece["body"], district, wanted, city.units)
            if hit:
                candidates.append((10.0, *hit))
        for sentence in _sentences(piece["body"], piece["body"].splitlines()[0] if piece["body"] else ""):
            named = districts_in(sentence, city.districts)
            if district and named and district not in named:
                continue
            bare = sentence
            for code in city.districts:
                bare = bare.replace(code, "")
            if needs_number and not re.search(r"\d", bare):
                continue
            overlap = len(wanted & stems(sentence))
            if overlap >= bar:
                in_title = len(wanted & stems(piece["title"]))
                own = 1.0 if district and district in named else 0.0
                candidates.append((overlap + 0.5 * in_title + own, sentence, sentence))
        for score, answer, quote in candidates:
            score -= 0.1 * place
            if best is None or score > best["score"]:
                best = {"score": score, "answer": answer, "quote": quote, "piece": piece}
    return best or {"refused": NOT_SAID}
