from __future__ import annotations

import re

CHECKS = [
    ("commands", 20, "Build, test and lint commands the assistant can run", r"(npm|pnpm|yarn|pytest|go test|make|cargo|mvn|gradle|\./run\.sh|ruff|eslint)"),
    ("layout", 10, "Where the code lives (directories or modules)", r"(src/|app/|lib/|packages?/|services?/|tests?/|directory|folder)"),
    ("conventions", 15, "Coding conventions the team enforces", r"(naming|style|convention|format|typed|type hints|lint|prefer|always use)"),
    ("test_rule", 15, "A testing rule (what must be covered before a change is done)", r"(test.{0,40}(before|first|must|every|cover)|(before|first|must|every|cover).{0,40}test)"),
    ("boundaries", 20, "Things it must not do or touch", r"(never|do not|don't|must not|off.?limits|forbidden|read.?only)"),
    ("review", 10, "How changes are reviewed and merged", r"(pull request|\bPR\b|review|branch|commit message|approv)"),
    ("secrets", 10, "Where secrets live and that they never go in the repo", r"(secret|credential|token|\.env|vault|api key)"),
]
SECRET_VALUE = re.compile(r"(sk-[A-Za-z0-9]{16,}|AKIA[0-9A-Z]{16}|ghp_[A-Za-z0-9]{20,}|password\s*[:=]\s*\S+)", re.I)
MAX_CHARS = 20_000


def grade(text: str) -> dict:
    if len(text) > MAX_CHARS:
        raise ValueError("file too large for this lab")
    results = []
    for key, weight, label, pattern in CHECKS:
        hit = re.search(pattern, text, re.I) is not None
        results.append({"id": key, "label": label, "weight": weight, "passed": hit})
    score = sum(r["weight"] for r in results if r["passed"])
    penalties = []
    if SECRET_VALUE.search(text):
        score = max(0, score - 40)
        penalties.append("A secret value is written into the file: remove it and rotate it")
    words = len(text.split())
    if words > 1500:
        score = max(0, score - 10)
        penalties.append("Over 1,500 words: the assistant reads all of it on every task, so trim to what changes its behaviour")
    if words < 40:
        penalties.append("Too short to steer anything")
    grade_ = "ready to share" if score >= 80 and not penalties else "needs work" if score >= 50 else "not usable yet"
    return {
        "score": score,
        "grade": grade_,
        "words": words,
        "checks": results,
        "penalties": penalties,
        "next": [r["label"] for r in results if not r["passed"]][:3],
    }


WEAK = "# Project\nThis is our app. Please write good code and be careful. Use best practices.\n"
STRONG = """# Orders service

## Commands
- Test: `pytest -q` (all tests must pass before a change is done)
- Lint: `ruff check src tests`

## Layout
- `src/orders/` API and domain code; `tests/` mirrors it.

## Conventions
- Type hints on every public function. Prefer small pure functions. Follow the existing naming.

## Testing
- Write the failing test first, then the fix. Every bug fix needs a regression test.

## Boundaries
- Never edit `migrations/` by hand. Do not touch `infra/` without asking. Production data is read-only.

## Review
- One branch per change, commit messages explain why, every pull request needs one human approval.

## Secrets
- Credentials live in the vault and `.env` (not committed). Never print a token.
"""
