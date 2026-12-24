"""Reads and writes answers in Markdown: a small header, then numbered steps with control names in bold."""
import re

from .models import Answer, Goal, Step, digest

BOLD = re.compile(r"\*\*(.+?)\*\*")
STEP = re.compile(r"^\s*(\d+)[.)]\s+(.*)$")
NOTHING = {"", "nothing", "nothing else", "none", "-"}
KEYS = {"id", "title", "customers_say", "verified_on", "goal", "may_change"}


class BadAnswer(ValueError):
    pass


def split(text: str) -> list[str]:
    """One pasted text can hold many answers. Each starts with a line of dashes followed by a header."""
    lines = text.replace("\r\n", "\n").lstrip("\ufeff").split("\n")
    starts = [i for i, line in enumerate(lines[:-1])
              if line.strip() == "---" and re.match(r"\s*(id|title)\s*:", lines[i + 1])]
    if not starts:
        return [text] if text.strip() else []
    return ["\n".join(lines[a:b]) for a, b in zip(starts, starts[1:] + [len(lines)], strict=True)]


def goal(text: str) -> Goal:
    if m := re.fullmatch(r"screen\s*[:=]?\s*(\S+)", text.strip()):
        return Goal(kind="screen", name=m[1])
    name, eq, value = (p.strip() for p in text.partition("="))
    if not (eq and name and value):
        raise BadAnswer(f"goal '{text}' is neither 'name = value' nor 'screen name'")
    return Goal(kind="state", name=name, value=value)


def parse(text: str) -> Answer:
    lines = text.replace("\r\n", "\n").lstrip("\ufeff").strip().split("\n")
    if lines[0].strip() != "---" or "---" not in [x.strip() for x in lines[1:]]:
        raise BadAnswer("the header between two lines of dashes is missing")
    end = next(i for i, x in enumerate(lines[1:], 1) if x.strip() == "---")
    head: dict[str, str] = {}
    lists: dict[str, list[str]] = {}
    key = ""
    # Not YAML on purpose: titles contain colons and values such as "no", which YAML would misread.
    for line in lines[1:end]:
        if line.strip().startswith("- ") and key:
            lists.setdefault(key, []).append(line.strip()[2:].strip())
        elif ":" in line:
            key, _, value = (p.strip() for p in line.partition(":"))
            if key not in KEYS:
                raise BadAnswer(f"unknown header line '{key}'")
            head[key] = value
        elif line.strip():
            raise BadAnswer(f"cannot read the header line '{line.strip()[:60]}'")
    for need in ("id", "title", "goal"):
        if not head.get(need):
            raise BadAnswer(f"the header has no {need}")
    may = head.get("may_change", "")
    allowed = [] if may.casefold() in NOTHING else [x.strip() for x in may.split(",")]
    steps = []
    for line in lines[end + 1:]:
        if m := STEP.match(line):
            words, names = m[2].strip(), BOLD.findall(m[2]) or [None]
            steps += [Step(number=int(m[1]), text=words, control=n and n.strip()) for n in names]
    if not any(s.control for s in steps):
        raise BadAnswer("no numbered step names a control in **bold**")
    return Answer(id=head["id"], title=head["title"], customers_say=lists.get("customers_say", []),
                  verified_on=head.get("verified_on", ""), goal=goal(head["goal"]),
                  may_change=allowed + lists.get("may_change", []), steps=steps)


def parse_many(texts: dict[str, str]) -> tuple[list[Answer], list[str]]:
    """Every readable answer, and one line for each that could not be read."""
    found: dict[str, Answer] = {}
    problems = []
    for name, text in texts.items():
        parts = split(text)
        if not parts:
            problems.append(f"{name}: empty")
        for n, part in enumerate(parts, 1):
            at = name if len(parts) == 1 else f"{name}, answer {n}"
            try:
                a = parse(part)
            except BadAnswer as e:
                problems.append(f"{at}: {e}")
                continue
            if a.id in found:
                problems.append(f"{at}: id {a.id} is used twice, only the first one was read")
            else:
                found[a.id] = a
    return list(found.values()), problems


def write(a: Answer) -> str:
    says = "".join(f"\n- {s}" for s in a.customers_say)
    lines = list(dict.fromkeys((s.number, s.text) for s in a.steps))
    steps = "\n".join(f"{n}. {t}" for n, t in lines)
    return (f"---\nid: {a.id}\ntitle: {a.title}\ncustomers_say:{says}\nverified_on: {a.verified_on}\n"
            f"goal: {a.goal}\nmay_change: {', '.join(a.may_change) or 'nothing else'}\n---\n{steps}\n")


def text_digest(a: Answer) -> str:
    return digest(write(a))
