"""Shrink a coding agent's history to a token budget, then check which facts the next step needs are still there."""

import math
import re

ROLES = ("system", "user", "assistant", "tool")
RECENT = 4
RULE = re.compile(r"\b(never|always|do not|don't|must|only|keep|without)\b", re.I)
ERROR = re.compile(r"\b(error|failed|failure|exception|traceback|refused|cannot)\b", re.I)
DECISION = re.compile(r"\b(decided|we will|going with|chose|instead of)\b", re.I)
PATH = re.compile(r"[\w./-]+\.(?:tsx?|jsx?|json|py|sql|css|toml|ya?ml|env|md)\b")
EDIT = re.compile(r"\b(edited|created|wrote|renamed|deleted|added)\b", re.I)


def tokens(text: str) -> int:
    return math.ceil(len(text) / 4)


def line(turn: dict) -> str:
    return f"{turn['role']}: {turn['text']}"


def size(lines: list[str]) -> int:
    return sum(tokens(x) for x in lines)


def fit_newest(lines: list[str], budget: int) -> list[str]:
    kept: list[str] = []
    for x in reversed(lines):
        if size(kept) + tokens(x) > budget:
            break
        kept.insert(0, x)
    return kept


def keep_recent(turns: list[dict], budget: int) -> list[str]:
    return fit_newest([line(t) for t in turns], budget)


def head_lines(turns: list[dict]) -> int:
    for i, t in enumerate(turns):
        if t["role"] == "user":
            return i + 1
    return 0


def head_tail(turns: list[dict], budget: int) -> list[str]:
    n = head_lines(turns)
    head = []
    for t in turns[:n]:
        if size(head) + tokens(line(t)) <= budget:
            head.append(line(t))
    return head + fit_newest([line(t) for t in turns[n:]], budget - size(head))


def stub(turn: dict) -> str:
    rows = turn["text"].splitlines()
    return f"tool: [{len(rows)} lines of output removed; first line: {rows[0][:80] if rows else ''}]"


def mask_tools(turns: list[dict], budget: int) -> list[str]:
    cut = len(turns) - RECENT
    masked = [{"role": "tool", "text": stub(t)[6:]} if t["role"] == "tool" and i < cut else t for i, t in enumerate(turns)]
    return head_tail(masked, budget)


def notes(turns: list[dict]) -> list[tuple[int, str]]:
    """(priority, note) pairs from older turns; 0 is dropped last."""
    found: list[tuple[int, str]] = []
    for t in turns:
        for row in t["text"].splitlines():
            s = row.strip()[:200]
            if not s:
                continue
            if t["role"] in ("system", "user") and RULE.search(s):
                found.append((0, f"rule: {s}"))
            elif DECISION.search(s):
                found.append((1, f"decision: {s}"))
            elif ERROR.search(s):
                found.append((2, f"error: {s}"))
            elif t["role"] == "assistant" and EDIT.search(s) and PATH.search(s):
                found.append((3, f"changed: {s}"))
    seen: set[str] = set()
    return [(p, n) for p, n in found if not (n in seen or seen.add(n))]


def structured_notes(turns: list[dict], budget: int) -> list[str]:
    old, new = turns[:-RECENT], turns[-RECENT:]
    picked: list[tuple[int, int, str]] = []
    used = 0
    for i, (p, n) in sorted(enumerate(notes(old)), key=lambda x: (x[1][0], -x[0])):
        if used + tokens(n) <= budget * 0.6:
            picked.append((i, p, n))
            used += tokens(n)
    head = [n for _, _, n in sorted(picked)]
    return head + fit_newest([line(t) for t in new], budget - used)


STRATEGIES = {
    "keep_recent": ("Keep the newest turns", keep_recent),
    "head_tail": ("Keep the task and the newest turns", head_tail),
    "mask_tools": ("Cut old tool output first", mask_tools),
    "structured_notes": ("Turn old turns into notes", structured_notes),
}


def norm(text: str) -> str:
    return " ".join(text.lower().split())


def score(turns: list[dict], facts: list[str], budget: int, price: float) -> list[dict]:
    full = size([line(t) for t in turns])
    out = []
    for key, (name, fn) in STRATEGIES.items():
        context = [line(t) for t in turns] if full <= budget else fn(turns, budget)
        text = norm("\n".join(context))
        lost = [f for f in facts if norm(f) not in text]
        out.append(
            {
                "key": key,
                "name": name,
                "tokens": size(context),
                "kept": len(facts) - len(lost),
                "total": len(facts),
                "lost": lost,
                "passed": not lost,
                "usd_per_1000_steps": round(size(context) * price / 1000, 4),
                "context": "\n".join(context),
            }
        )
    return out


def smallest_budget(turns: list[dict], facts: list[str], key: str) -> int | None:
    """Smallest budget, in steps of 50 tokens, from which the case passes at every larger budget."""
    fn = STRATEGIES[key][1]
    full = size([line(t) for t in turns])
    best = None
    for budget in range(math.ceil(full / 50) * 50, 0, -50):
        context = [line(t) for t in turns] if full <= budget else fn(turns, budget)
        text = norm("\n".join(context))
        if any(norm(f) not in text for f in facts):
            break
        best = budget
    return best


def evaluate(cases: list[dict], budget: int, price: float) -> list[dict]:
    rows = []
    scored = [(c, score(c["turns"], c["facts"], budget, price)) for c in cases]
    for i, (key, (name, _)) in enumerate(STRATEGIES.items()):
        results = [s[i] for _, s in scored]
        rows.append(
            {
                "key": key,
                "name": name,
                "passed": sum(r["passed"] for r in results),
                "cases": len(cases),
                "kept": sum(r["kept"] for r in results),
                "total": sum(r["total"] for r in results),
                "tokens": round(sum(r["tokens"] for r in results) / len(results)),
                "detail": [
                    {"case": c["id"], "title": c["title"], "lost": s[i]["lost"], "needs": smallest_budget(c["turns"], c["facts"], key)}
                    for c, s in scored
                ],
            }
        )
    return rows


def parse(text: str) -> list[dict]:
    """Lines that start with a role open a turn; other lines continue it."""
    turns: list[dict] = []
    for row in text.splitlines():
        m = re.match(r"(system|user|assistant|tool):\s?(.*)", row)
        if m:
            turns.append({"role": m[1], "text": m[2]})
        elif turns:
            turns[-1]["text"] += "\n" + row
        elif row.strip():
            raise ValueError("The session must start with system:, user:, assistant: or tool:")
    if not turns:
        raise ValueError("The session is empty")
    return turns
