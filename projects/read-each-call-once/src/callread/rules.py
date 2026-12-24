"""A team's own meaning, written as a rule over shared facts: `agreed_time and not cancelled`.

Answers have three values. None means nobody can say yet, and it stays None unless the rest settles the rule."""
import re

WORDS = re.compile(r"\s*([A-Za-z_][A-Za-z0-9_]*|[()])")
MAX_LENGTH, MAX_DEPTH = 300, 20


class BadRule(ValueError):
    pass


def parse(text: str, facts: set[str]):
    if not text.strip():
        raise BadRule("Write a rule first, for example: price_given and not agreed_time.")
    if len(text) > MAX_LENGTH:
        raise BadRule(f"A rule may have {MAX_LENGTH} characters.")
    words, at = [], 0
    while text[at:].strip():
        found = WORDS.match(text, at)
        if not found:
            raise BadRule(f"“{text[at:].strip()[0]}” cannot be used in a rule. Use facts, and, or, not and brackets.")
        word = found[1]
        words.append(word.lower() if word.lower() in ("and", "or", "not") else word)
        at = found.end()
    tree, rest = _either(words, 0, facts, 0)
    if rest < len(words):
        raise BadRule(f"“{words[rest]}” is not expected there. Join facts with and, or.")
    return tree


def _either(w, i, facts, depth):
    return _join("or", _both, w, i, facts, depth)


def _both(w, i, facts, depth):
    return _join("and", _one, w, i, facts, depth)


def _join(word, inner, w, i, facts, depth):
    left, i = inner(w, i, facts, depth)
    parts = [left]
    while i < len(w) and w[i] == word:
        right, i = inner(w, i + 1, facts, depth)
        parts.append(right)
    return (left if len(parts) == 1 else (word, *parts)), i


def _one(w, i, facts, depth):
    if depth > MAX_DEPTH:
        raise BadRule("That rule has too many brackets inside each other.")
    if i >= len(w):
        raise BadRule("The rule stops too early. A fact is missing at the end.")
    if w[i] == "not":
        inner, i = _one(w, i + 1, facts, depth + 1)
        return ("not", inner), i
    if w[i] == "(":
        inner, i = _either(w, i + 1, facts, depth + 1)
        if i >= len(w) or w[i] != ")":
            raise BadRule("A closing bracket is missing.")
        return inner, i + 1
    if w[i] in ("and", "or", ")"):
        raise BadRule(f"A fact is missing before “{w[i]}”.")
    if w[i] not in facts:
        raise BadRule(f"The shared read has no fact “{w[i]}”. It has {', '.join(sorted(facts))}.")
    return w[i], i + 1


def answer(tree, values: dict[str, bool | None]) -> bool | None:
    if isinstance(tree, str):
        return values.get(tree)
    word, *parts = tree
    got = [answer(p, values) for p in parts]
    if word == "not":
        return None if got[0] is None else not got[0]
    settles = word == "or"
    if settles in got:
        return settles
    return None if None in got else not settles


def used(tree) -> set[str]:
    return {tree} if isinstance(tree, str) else set().union(*(used(p) for p in tree[1:]))
