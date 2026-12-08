"""Model prompts and the checks that decide whether a model answer is accepted."""
import re

PICK_SYSTEM = "You choose one repair for a school timetable. Reply with one letter in the form pick=B and nothing else."
NOTICE_SYSTEM = ("You write two short sentences to teachers about timetable changes. Use only the facts given: "
                 "same section codes, rooms, periods, names and numbers. Make no promises.")

PICK_RE = re.compile(r"pick\s*=\s*([A-Z])\b|^\s*([A-Z])\s*$", re.I | re.M)
BANNED = ("guarantee", "promise", "definitely", "never", "always", "no further changes", "will not change")
TOKEN_RE = re.compile(r"\bS\d{2}\b|\bR\d{3}\b|\bLAB\d\b|\bGYM\b|\b(?:Ms|Mr) [A-Z][a-z]+\b|\b\d+(?:\.\d+)?\b")


def pick_prompt(problem: str, opts: list[dict]) -> tuple[str, str]:
    lines = []
    for o in opts:
        left = o["final_unmet"] if o.get("final_unmet") is not None else o["unmet"]
        lines.append(f"{o['label']}: {o['text']} (requests left unmet when finished: {left})")
    return PICK_SYSTEM, f"Problem: {problem}\nPick the option with the fewest unmet requests.\n" + "\n".join(lines) + "\nAnswer:"


def parse_pick(text: str) -> str | None:
    m = PICK_RE.search(text)
    return (m.group(1) or m.group(2)).upper() if m else None


def judge_pick(text: str, opts: list[dict]) -> dict:
    letter = parse_pick(text)
    labels = [o["label"] for o in opts]
    if letter is None:
        return {"ok": False, "check": "no letter found in the form pick=B"}
    if letter not in labels:
        return {"ok": False, "check": f"{letter} is not one of the offered options ({', '.join(labels)})", "letter": letter}
    chosen = next(o for o in opts if o["label"] == letter)
    best = opts[0]

    def key(o: dict) -> int:
        return o["final_unmet"] if o.get("final_unmet") is not None else o["unmet"]

    return {"ok": True, "letter": letter, "option": chosen, "agrees": letter == best["label"], "gap": key(chosen) - key(best)}


def notice_facts(steps: list[str], unmet: int, total: int, open_n: int) -> str:
    tail = f"{unmet} of {total} course requests have no seat." if unmet else f"All {total} course requests are seated."
    if open_n:
        tail += f" {open_n} problem(s) still need a person."
    return "Changes: " + "; ".join(steps) + ". " + tail


def verify_notice(text: str, facts: str) -> tuple[bool, str]:
    t = text.strip()
    if len(t) < 20 or len(t) > 480:
        return False, "length outside 20-480 characters"
    low = t.lower()
    for b in BANNED:
        if b in low:
            return False, f"makes a promise ('{b}')"
    allowed = set(TOKEN_RE.findall(facts))
    for tok in TOKEN_RE.findall(t):
        if tok not in allowed:
            return False, f"'{tok}' is not in the facts"
    if not any(tok.startswith(("S", "Ms", "Mr")) for tok in TOKEN_RE.findall(t)):
        return False, "names no section or teacher"
    return True, ""


def guard_cases() -> list[dict]:
    opts = [{"label": "A", "unmet": 3, "final_unmet": 3}, {"label": "B", "unmet": 5, "final_unmet": 9}]
    facts = notice_facts(["S07 Biology: LAB2 to LAB1"], 3, 576, 0)
    rows = [
        ("pick: a listed letter", judge_pick("pick=B", opts)["ok"], True),
        ("pick: a letter that was never offered", judge_pick("pick=E", opts)["ok"], False),
        ("pick: prose with no letter", judge_pick("I would move the lab class.", opts)["ok"], False),
        ("notice: only facts from the repair", verify_notice("S07 Biology moves from LAB2 to LAB1; 3 requests stay unseated.", facts)[0], True),
        ("notice: an invented room", verify_notice("S07 Biology moves to R104; 3 requests stay unseated.", facts)[0], False),
        ("notice: an invented number", verify_notice("S07 Biology moves to LAB1; 40 requests stay unseated.", facts)[0], False),
        ("notice: a promise", verify_notice("S07 Biology moves to LAB1 and we guarantee no more changes.", facts)[0], False),
        ("notice: names nothing", verify_notice("Some classes have moved to other rooms this term.", facts)[0], False),
    ]
    return [{"case": c, "accepted": got, "ok": got == want} for c, got, want in rows]
