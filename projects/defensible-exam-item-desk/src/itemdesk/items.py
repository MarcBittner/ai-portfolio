"""Exam items as text, and what is wrong with each one."""
import re
from dataclasses import dataclass, field, replace

from . import calc
from .calc import Unreadable, Worked, fits, option_number, question

LETTERS = "ABCD"
LEVELS = ["Remember", "Understand", "Apply", "Analyze"]
MAX_ITEMS = 80
MAX_FIELD = 1500
COMMON = """about above after again also among because before being below between could does during each first from have into least more most must
only other over same should some such than that their them then there these they this those through under until what when where which while with
within without would your best following team process project"""
STOP = frozenset(COMMON.split())


class InputError(ValueError):
    pass


@dataclass(frozen=True)
class Item:
    id: str
    domain: str
    level: str
    stem: str
    options: tuple
    key: str
    ref: str = ""
    read: str = ""

    def text(self) -> str:
        head = [("Item", self.id), ("Domain", self.domain), ("Level", self.level), ("Syllabus", self.ref), ("Read", self.read), ("Stem", self.stem)]
        return "\n".join([f"{k}: {v}" for k, v in head if v] + [f"{a}) {o}" for a, o in zip(LETTERS, self.options, strict=True)] + [f"Key: {self.key}"])

    @property
    def answer(self) -> str:
        return self.options[LETTERS.index(self.key)]


def parse(text: str) -> list[Item]:
    items: list[Item] = []
    found: dict = {}
    start = 0

    def close():
        if not found:
            return
        name = found.get("item") or f"line {start}"
        lacks = [k for k in ("item", "domain", "level", "stem", "a", "b", "c", "d", "key") if not found.get(k)]
        if lacks:
            raise InputError(f"Item {name}: {', '.join(x.upper() + ')' if len(x) == 1 else x.capitalize() for x in lacks)} missing. "
                             "An item has Item, Domain, Level, Stem, A) to D) and Key")
        if long := next((k for k, v in found.items() if len(v) > MAX_FIELD), None):
            raise InputError(f"Item {name[:40]}: {long.upper() + ')' if len(long) == 1 else long.capitalize()} is longer than {MAX_FIELD:,} characters")
        key = found["key"].strip(" .)").upper()
        if key not in LETTERS or len(key) != 1:
            raise InputError(f"Item {name}: the key must be A, B, C or D, not {found['key'][:20]!r}")
        level = next((x for x in LEVELS if x.lower() == found["level"].lower().replace("analyse", "analyze")), None)
        if not level:
            raise InputError(f"Item {name}: level {found['level'][:20]!r} is not one of {', '.join(LEVELS)}")
        if any(i.id == found["item"] for i in items):
            raise InputError(f"Two items are called {found['item'][:40]}")
        items.append(Item(found["item"], found["domain"], level, found["stem"], tuple(found[x.lower()] for x in LETTERS), key,
                          found.get("syllabus", ""), found.get("read", "")))

    last = ""
    for n, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or set(line) <= set("-="):
            last = ""
            continue
        m = re.match(r"(item|domain|level|syllabus|read|stem|key)\s*:\s*(.*)$", line, re.I) or re.match(r"([A-D])\s*[).]\s+(.*)$", line)
        if m:
            name = m[1].lower()
            if name == "item":
                close()
                found, start = {}, n
            elif not found:
                raise InputError(f"Line {n}: an item starts with 'Item: ' and its number")
            if name in found:
                raise InputError(f"Line {n}: {m[1]} appears twice in item {found.get('item')}")
            found[name] = m[2].strip()
            last = name
        elif last in ("stem", "a", "b", "c", "d"):
            found[last] += " " + line
        else:
            raise InputError(f"Line {n}: cannot read {line[:60]!r}")
    close()
    if not items:
        raise InputError("There is no item in the text")
    if len(items) > MAX_ITEMS:
        raise InputError(f"This demo takes at most {MAX_ITEMS} items at once")
    return items


@dataclass
class Finding:
    code: str
    text: str
    fix: str  # "edit" a rule can repair it, "writer" a person has to, "key" the key moves, "note" advice only


@dataclass
class Report:
    item: Item
    findings: list
    worked: Worked | None
    notes: list  # one line for each option
    counts_as: str = ""  # the level the stem really asks for
    state: str = ""
    extra: dict = field(default_factory=dict)


def significant(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z]{4,}", text.lower()) if w not in STOP}


def terms_of(text: str) -> list[tuple[str, str]]:
    """'mistake-proofing, not fool-proofing' lines."""
    out = []
    for n, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        good, sep, bad = line.partition(", not ")
        if not sep or not good.strip() or not bad.strip():
            raise InputError(f"House terms line {n}: write it as 'mistake-proofing, not fool-proofing'")
        out.append((good.strip(), bad.strip()))
    return out[:60]


def pattern_of(term: str) -> re.Pattern:
    return re.compile(r"(?<!\w)" + r"[-\s]+".join(re.escape(w) for w in re.split(r"[-\s]+", term)) + r"(?!\w)", re.I)


NEGATIVE = re.compile(r"\b(not|except|(?<!at )least)\b")
DEFINES = re.compile(r"^(what (is|are) (a|an|the)? ?(definition|meaning|name)?|what does .* (mean|stand for)|which (term|word) )", re.I)


def writing(item: Item, terms: list) -> tuple[list[Finding], str]:
    out, asked, key = [], question(item.stem), item.answer
    rest = [o for a, o in zip(LETTERS, item.options, strict=True) if a != item.key]
    if len({" ".join(o.lower().split()) for o in item.options}) < 4:
        out.append(Finding("twice", "Two options are the same.", "writer"))
    if m := NEGATIVE.search(asked):
        out.append(Finding("negative", f"The question turns on a small '{m[1]}'. A candidate who knows the topic can read past it.", "edit"))
    if any(re.search(r"\b(all|none) of the above\b|\bboth [a-d] and [a-d]\b", o, re.I) for o in item.options):
        out.append(Finding("above", "An 'all of the above' option rewards a candidate who recognizes only two answers.", "writer"))
    if len(key) > 40 and len(key) > 1.5 * max(map(len, rest)):
        out.append(Finding("longest", f"The key has {len(key)} characters, the next longest option {max(map(len, rest))}. Length gives it away.", "writer"))
    extreme = re.compile(r"\b(always|never|all|every|none|completely|must)\b", re.I)
    if sum(bool(extreme.search(o)) for o in rest) >= 2 and not extreme.search(key):
        out.append(Finding("absolute", "Two or more wrong options use words like 'always' or 'never', and the key does not. That gives them away.", "writer"))
    if option_number(key) is None:
        echo = {w for w in significant(item.stem) & significant(key) if len(w) >= 6 and not any(w in o.lower() for o in rest)}
        if echo:
            out.append(Finding("echo", f"The stem and the key share the word '{sorted(echo)[0]}', and no other option has it.", "writer"))
    if item.stem.rstrip(" :?_.").lower().endswith(" an") and sum(o.strip()[:1].lower() in "aeiou" for o in item.options) == 1:
        out.append(Finding("grammar", "The stem ends in 'an', and one option alone starts with a vowel.", "writer"))
    for good, bad in terms:
        if any(pattern_of(bad).search(t) for t in (item.stem, *item.options)):
            out.append(Finding("term", f"The syllabus says '{good}', not '{bad}'.", "edit"))
    counts = item.level
    if item.level in ("Apply", "Analyze") and DEFINES.search(asked) and not re.search(r"\d", item.stem) and len(item.stem.split()) < 14:
        counts = "Remember"
        out.append(Finding("level", f"It is filed under {item.level}, but the stem only asks for a definition. It counts as Remember.", "edit"))
    return out, counts


def check(item: Item, terms: list = ()) -> Report:
    findings, counts = writing(item, terms)
    notes = ["" for _ in LETTERS]
    try:
        # Options in words ask for a meaning, whatever numbers the stem holds.
        worked = calc.work(item.stem, item.read) if option_number(item.answer) else None
    except (Unreadable, TypeError) as e:
        worked = None
        findings.insert(0, Finding("numbers", f"Not worked out: {e}. Correct the stem, add a Read line, or confirm the key yourself.", "note"))
    if worked and worked.missing:
        lacks = ", ".join(m.replace("_", " ") for m in worked.missing)
        findings.insert(0, Finding("missing", f"Not worked out: it seems to ask for {worked.title.lower()}, but no value for {lacks} "
                                   "was read. Add it to the stem or to a Read line, or confirm the key yourself.", "note"))
    elif worked and worked.unused:
        findings.insert(0, Finding("unused", f"The calculation has no place for {', '.join(worked.unused)} in the stem. It may ask for something else, "
                                   "so no answer is judged. Add a Read line, or confirm the key yourself.", "note"))
    elif worked:
        findings[:0] = judge(item, worked, notes)
    r = Report(item, findings, worked, notes, counts)
    r.state = state_of(r)
    return r


def judge(item: Item, w: Worked, notes: list) -> list[Finding]:
    out: list[Finding] = []
    hits: dict[int, list] = {}
    for n, option in enumerate(item.options):
        good = [r for r in w.right if fits(option, r.value, w.unit)]
        if good:
            hits[n] = good
            notes[n] = "Right: " + "; or ".join(r.name for r in good)
            continue
        bad = next((r for r in w.mistakes if fits(option, r.value, w.unit)), None)
        notes[n] = f"Mistake: {bad.name}" if bad else "No usual mistake leads here"
    k = LETTERS.index(item.key)
    if len(hits) > 1:
        both = " and ".join(LETTERS[n] for n in hits)
        names = " ".join(f"{LETTERS[n]}: {hits[n][0].name}." for n in hits)
        same = {id(r) for n in hits for r in hits[n]}
        why = "The stem does not say which one it wants." if len(same) > 1 else "Both print the same value."
        out.append(Finding("two", f"{both} can both be defended. {names} {why}", "edit"))
        if k not in hits:
            out.append(Finding("key", f"The key {item.key} is neither of them.", "key"))
    elif not hits:
        value = calc.written(w.right[0].value, item.options[k], w.unit)
        out.append(Finding("none", f"No option is right. The numbers in the stem give {value}.", "edit"))
    elif k not in hits:
        n = next(iter(hits))
        out.append(Finding("key", f"The key is {item.key}, but the numbers in the stem give {LETTERS[n]}, {item.options[n]}. {notes[k]}.", "key"))
    if len(w.right) > 1 and len(hits) == 1:
        lost = next(r for r in w.right if r not in next(iter(hits.values())))
        out.append(Finding("open", f"The stem leaves the convention open. A candidate who works {lost.name} finds no answer.", "edit"))
    idle = [LETTERS[n] for n, t in enumerate(notes) if t.startswith("No usual")]
    if idle and hits:
        out.append(Finding("idle", f"No usual mistake leads to {' or '.join(idle)}, so few candidates will choose it.", "note"))
    return out


def state_of(r: Report) -> str:
    fixes = {f.fix for f in r.findings}
    if "writer" in fixes:
        return "rewrite"
    if "edit" in fixes:
        return "edit"
    if "key" in fixes:
        return "rekey"
    return "clean" if r.worked and r.worked.right and not r.worked.unused else "confirm"


def add_sentence(stem: str, sentence: str) -> str:
    return f"{stem.rstrip()} {sentence}"


def repair(item: Item, terms: list = ()) -> tuple[Item, list[str]]:
    """The smallest repair the rules know. What needs a writer is left alone."""
    did: list[str] = []
    for _ in range(12):
        r = check(item, terms)
        codes = {f.code: f for f in r.findings if f.fix in ("edit", "key")}
        w = r.worked
        k = LETTERS.index(item.key)
        if "two" in codes or "open" in codes:
            want = next((x for x in w.right if fits(item.answer, x.value, w.unit)), None) or next(
                (x for x in w.right if any(fits(o, x.value, w.unit) for o in item.options)), w.right[0])
            if len(w.right) > 1 and want.say not in item.stem:
                item = replace(item, stem=add_sentence(item.stem, want.say))
                did.append(f"Added to the stem: \"{want.say}\"")
                continue
            twin = next((n for n, o in enumerate(item.options) if n != k and fits(o, want.value, w.unit)), None)
            new = spare(item, w)
            if new is None or twin is None:
                break
            item = swap(item, twin, new[0])
            did.append(f"Option {LETTERS[twin]} printed the right value too. It is now {new[0]}: {new[1]}")
        elif "none" in codes:
            text = calc.written(w.right[0].value, item.answer, w.unit)
            did.append(f"Option {item.key} was {item.answer}. It is now {text}, the value the stem gives")
            item = swap(item, k, text)
        elif "key" in codes:
            n = next(n for n, o in enumerate(item.options) if any(fits(o, x.value, w.unit) for x in w.right))
            did.append(f"Key changed from {item.key} to {LETTERS[n]}")
            item = replace(item, key=LETTERS[n])
        elif "negative" in codes:
            asked = question(item.stem)
            item = replace(item, stem=item.stem.replace(asked, NEGATIVE.sub(lambda m: m[1].upper(), asked)))
            did.append("The negative word is in capitals")
        elif "term" in codes:
            for good, bad in terms:
                rx = pattern_of(bad)
                if any(rx.search(t) for t in (item.stem, *item.options)):
                    def put(m, good=good):
                        return good[0].upper() + good[1:] if m[0][0].isupper() else good
                    item = replace(item, stem=rx.sub(put, item.stem), options=tuple(rx.sub(put, o) for o in item.options))
                    did.append(f"'{bad}' is now '{good}'")
            if not did:
                break
        elif "level" in codes:
            did.append(f"Level changed from {item.level} to {r.counts_as}")
            item = replace(item, level=r.counts_as)
        else:
            idle = [n for n, t in enumerate(r.notes) if t.startswith("No usual")] if w and w.right and did else []
            new = spare(item, w) if idle else None
            if not new:
                break
            did.append(f"Option {LETTERS[idle[0]]} was {item.options[idle[0]]}, which no usual mistake gives. It is now {new[0]}: {new[1]}")
            item = swap(item, idle[0], new[0])
    return item, did


def swap(item: Item, n: int, text: str) -> Item:
    return replace(item, options=tuple(text if k == n else o for k, o in enumerate(item.options)))


def spare(item: Item, w: Worked) -> tuple[str, str] | None:
    """The value of a usual mistake that no option shows yet."""
    for m in w.mistakes:
        if m.value <= 0 or any(fits(o, m.value, w.unit) for o in item.options):
            continue
        text = calc.written(m.value, item.answer, w.unit)
        if text not in item.options and option_number(text)[0] > 0 and not any(fits(text, x.value, w.unit) for x in w.right):
            return text, m.name
    return None


def brief(r: Report) -> str:
    """The note that goes back to the writer."""
    todo = {
        "twice": "Replace one of the two equal options.", "above": "Replace the 'of the above' option by one concrete, plausible answer.",
        "longest": "Bring all four options to about the same length. Move the explanation into the rationale.",
        "absolute": "Take 'always' and 'never' out of the wrong options, or make them wrong for another reason.",
        "echo": "Reword the stem or the key so that they share no telling word.", "grammar": "End the stem in 'a or an', or reword it."}
    lines = [f"Item {r.item.id}, {r.item.domain}, {r.counts_as or r.item.level}:"]
    lines += [f"- {f.text} {todo.get(f.code, '')}".rstrip() for f in r.findings if f.fix != "note"]
    return "\n".join(lines)


def enemies(items: list[Item]) -> list[dict]:
    """Pairs that must not meet in one form."""
    out = []
    plain = {i.id: " ".join(re.findall(r"[a-z0-9]+", i.stem.lower())) for i in items}
    solved = {}
    for i in items:
        try:
            w = calc.work(i.stem, i.read)
        except (Unreadable, TypeError):
            continue
        if w and w.right:
            solved[i.id] = (w.kind, sorted(map(str, w.values.items())))
    for n, a in enumerate(items):
        for b in items[n + 1:]:
            for x, y in ((a, b), (b, a)):
                phrase = " ".join(re.findall(r"[a-z0-9]+", x.answer.lower()))
                if len(phrase.split()) >= 3 and f" {phrase} " in f" {plain[y.id]} ":
                    out.append({"a": x.id, "b": y.id, "why": f"The stem of {y.id} contains the key of {x.id}: \"{x.answer}\"."})
                    break
            else:
                if a.id in solved and solved[a.id] == solved.get(b.id):
                    out.append({"a": a.id, "b": b.id, "why": f"{a.id} and {b.id} ask for the same calculation with the same numbers."})
    return out
