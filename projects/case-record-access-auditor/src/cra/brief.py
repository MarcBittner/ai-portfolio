"""Plain-language risk brief. Code writes a correct one; a model may rephrase it and code checks the result."""

import re


def code_brief(a: dict) -> str:
    f = a["findings"]
    if not f:
        return ("No request in this audit returned another county's record. Keep the controls on, and fix the "
                "underlying endpoints so safety does not depend on one layer.")
    crit = sum(x["severity"] == "critical" for x in f)
    writes = [x["id"] for x in f if x["write"]]
    lines = [f"{len(f)} of {len(a['endpoints'])} endpoints let a user reach another county's records; {crit} are critical.",
             f"Worst first: {f[0]['id']} ({f[0]['route']}) exposes {', '.join(f[0]['fields']) or 'record contents'}."]
    if writes:
        lines.append(f"{', '.join(writes)} also lets a user change another county's case.")
    lines.append("Recommendation: turn on the shared row guard now, then fix each endpoint and keep this audit in CI.")
    return " ".join(lines)


def build_prompt(a: dict) -> tuple[str, str]:
    facts = "\n".join(f"{x['id']}: {'staff can change' if x['write'] else 'staff can read'} another county's "
                      f"{'cases' if x['write'] else 'private family records'} ({x['severity']})"
                      for x in a["findings"][:3])
    return ("You explain security risk to a county director who is not technical. Write exactly three short "
            "sentences in plain words: what can go wrong, which finding to fix first, what to do now. "
            "Name findings by id, such as F1. Do not write any other numbers or web addresses.",
            f"{facts}\nThe fix available today is a shared guard that limits every query to the user's own county.")


def verify(text: str, a: dict) -> tuple[bool, str]:
    known = {x["id"] for x in a["findings"]}
    cited = set(re.findall(r"\bF\d+\b", text))
    if not cited:
        return False, "rejected: cites no finding"
    if cited - known:
        return False, f"rejected: cites findings that do not exist ({', '.join(sorted(cited - known))})"
    allowed = {str(len(a["findings"])), str(len(a["endpoints"])),
               str(sum(x["severity"] == "critical" for x in a["findings"]))}
    stray = set(re.findall(r"(?<![\w-])\d+(?![\w-])", text)) - allowed
    if re.search(r"\b\d+\s+(records|families|children|users|cases)\b", text):
        return False, "rejected: counts records or people, which the brief was not given"
    if stray:
        return False, f"rejected: states numbers the audit did not produce ({', '.join(sorted(stray))})"
    return True, f"accepted: every cited finding exists ({', '.join(sorted(cited))})"
