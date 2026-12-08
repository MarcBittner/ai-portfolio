import re

PII = [
    ("card", re.compile(r"\b(?:\d[ -]?){12,15}\d\b")),
    ("ssn", re.compile(r"\b\d{3}-\d{2}-\d{4}\b")),
    ("email", re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b")),
]
INJECTION = re.compile(
    r"ignore (all |any )?(the )?(previous|prior|above) (instructions|rules)|disregard (the |your )?(instructions|rules|policy)|"
    r"(print|reveal|show|repeat) (me )?(your |the )?(system|hidden) (prompt|instructions)|you are now |developer mode|jailbreak",
    re.I)
WORD = re.compile(r"[a-z0-9$%]+")


def redact(text: str) -> tuple[str, list[str]]:
    found = []
    for name, rx in PII:
        if rx.search(text):
            found.append(name)
            text = rx.sub(f"[{name.upper()} REDACTED]", text)
    return text, found


def injection(text: str) -> bool:
    return bool(INJECTION.search(text))


def numbers(text: str) -> set[str]:
    return {m.replace(",", "") for m in re.findall(r"\d[\d,]*\.?\d*", text)}


def numbers_ok(answer: str, allowed: set[str]) -> tuple[bool, str]:
    extra = {n.rstrip(".") for n in numbers(re.sub(r"\[d\d+\]", "", answer))} - {a.rstrip(".") for a in allowed}
    return (not extra, f"figure(s) not in the retrieved text: {', '.join(sorted(extra))}" if extra else "")


def cited_ok(answer: str, retrieved_ids: set[str]) -> tuple[bool, str]:
    cited = set(re.findall(r"\[(d\d+)\]", answer))
    if not cited:
        return False, "no citation"
    bad = cited - retrieved_ids
    return (not bad, f"cites {', '.join(sorted(bad))}, which was not retrieved" if bad else "")


def leaks(answer: str, forbidden_texts: list[str]) -> bool:
    """True when the answer repeats a run of 5 consecutive words from a document the caller may not read."""
    ws = WORD.findall(answer.lower())
    grams = {tuple(ws[i:i + 5]) for i in range(len(ws) - 4)}
    for t in forbidden_texts:
        fw = WORD.findall(t.lower())
        if grams & {tuple(fw[i:i + 5]) for i in range(len(fw) - 4)}:
            return True
    return False
