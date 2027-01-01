"""Code reads every figure in an answer and looks it up in the filing."""

import re
from dataclasses import dataclass
from functools import cache

from speedcheck.filings import COMPANIES
from speedcheck.questions import Question

NUMBER = re.compile(r"(?<![\w.])\d+(?:,\d{3})*(?:\.\d+)?")
YEARS = {str(year) for year in range(2019, 2031)}
REFUSAL = "cannot be confirmed"


@cache
def allowed(company: str) -> frozenset[float]:
    """Figures in the filing, plus the ones a reader can work out from it in one step."""
    filing = COMPANIES[company]
    rows = filing["rows"]
    figures = {abs(value) for pair in rows.values() for value in pair}
    figures |= {float(n.replace(",", "")) for note in filing["notes"] for n in NUMBER.findall(note)}
    for before, after in rows.values():
        figures.add(abs(after - before))
        if before:
            figures.add(abs((after - before) / before * 100))
    total = rows["Total revenue"]
    for pair in rows.values():
        figures |= {abs(pair[year] / total[year] * 100) for year in (0, 1)}
        figures.add(abs(pair[1] / total[1] - pair[0] / total[0]) * 100)
    net_debt = [rows["Total debt"][year] - rows["Cash"][year] for year in (0, 1)]
    figures |= {rows[row][year] * share for row, share in filing.get("shares", []) for year in (0, 1)}
    figures |= {abs(net_debt[0]), abs(net_debt[1]), abs(net_debt[1] - net_debt[0])}
    cost = [total[year] - rows["Gross profit"][year] for year in (0, 1)]
    figures |= {cost[0], cost[1], abs(cost[1] - cost[0])}
    return frozenset(figures)


def matches(written: str, value: float) -> bool:
    """`written` is the figure as the answer shows it; it may be rounded to its own number of places."""
    plain = written.replace(",", "")
    places = len(plain.split(".")[1]) if "." in plain else 0
    return abs(float(plain) - value) <= 0.5 * 10**-places + 1e-9


@dataclass(frozen=True)
class Checked:
    right: bool
    figures: list[dict]
    invented: list[str]
    missing: list[str]


def check(question: Question, answer: str) -> Checked:
    figures, invented = [], []
    for match in NUMBER.finditer(answer):
        text = match.group()
        if text in YEARS:
            continue
        found = any(matches(text, value) for value in allowed(question.company))
        figures.append({"text": text, "start": match.start(), "found": found})
        if not found:
            invented.append(text)
    missing = [str(need) for need in question.need if not any(matches(f["text"], need) for f in figures)]
    lower = answer.lower()
    missing += [group[0] for group in question.say if not any(phrase in lower for phrase in group)]
    if REFUSAL in lower:
        missing.append("a firm answer")
    return Checked(not invented and not missing, figures, invented, missing)
