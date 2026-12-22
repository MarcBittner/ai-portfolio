"""Deterministic checks on every causal statement, whoever wrote it."""
import re

BLAME = re.compile(r"\b(careless|negligen\w*|fault of|to blame|lazy|should have known|human error|complacen\w*)\b", re.I)
NUMBER = re.compile(r"\d+(?:\.\d+)?")


def check(statement: str, cites: list[str], retrieved: set[str], texts: dict[str, str]) -> list[str]:
    problems = []
    if not statement.strip():
        problems.append("empty statement")
    if not cites:
        problems.append("cites no evidence")
    unknown = [c for c in cites if c not in retrieved]
    if unknown:
        problems.append(f"cites a record that is not in the evidence for this statement: {', '.join(unknown)}")
    cited = " ".join(texts.get(c, "") for c in cites)
    body = re.sub(r"\[[^\]]*\]|\b[A-Z]-\d+\b", " ", statement)
    invented = sorted(set(NUMBER.findall(body)) - set(NUMBER.findall(cited)))
    if invented:
        problems.append(f"figure not in the cited evidence: {', '.join(invented)}")
    if BLAME.search(statement):
        problems.append("blames a person instead of naming a system condition")
    return problems
