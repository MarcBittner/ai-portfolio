import re

INTAKE_SYSTEM = (
    "Sort an insurance engineering request. Reply only in the form: initiative=<uw|claims|broker|evidence>; "
    "class=<public|internal|npi|phi>; blast=<low|medium|high>. uw = underwriting and pricing; claims = claims handling; "
    "broker = broker portal and quotes; evidence = audit and compliance reports. phi = medical or health details; "
    "npi = personal or financial details; blast = harm of a wrong change (pricing, reserves, login = high).\n"
    "Request: Show diagnosis codes on the claim page\nAnswer: initiative=claims; class=phi; blast=medium\n"
    "Request: Fix a typo in the quote email footer\nAnswer: initiative=broker; class=public; blast=low\n"
    "Request: Change how premiums are rated for restaurants\nAnswer: initiative=uw; class=internal; blast=high\n"
    "Request: Export the access list for the auditors\nAnswer: initiative=evidence; class=internal; blast=low"
)

BANNED = re.compile(r"\b(compliant|certified|guarantee[sd]?|fully secure|risk[- ]free)\b", re.I)
_NUM = re.compile(r"\d+(?:\.\d+)?")


def board_facts(p: dict) -> dict:
    e = p["economics"]
    nums = {p["committed"], p["deferred"], p["hours"]["used"], p["hours"]["cap"], e["saved_hours"], e["review_hours"],
            e["rework_hours"], len(p["flags"])}
    return {
        "committed": p["committed"], "deferred": p["deferred"], "hours_used": p["hours"]["used"],
        "hours_cap": p["hours"]["cap"], "saved_hours": e["saved_hours"], "review_hours": e["review_hours"],
        "rework_hours": e["rework_hours"], "bottleneck": p["bottleneck"], "blocked": p["blocked"],
        "flags": [f["text"] for f in p["flags"]], "allowed_numbers": sorted(nums),
    }


def board_prompt(p: dict) -> tuple[str, str]:
    f = board_facts(p)
    system = ("Write two plain sentences for a company board about this engineering plan. Use only the numbers given. "
              "Name the bottleneck. Never say compliant, certified or guaranteed.")
    facts = (f"Committed items: {f['committed']}. Deferred: {f['deferred']}. Engineer hours used {f['hours_used']} of "
             f"{f['hours_cap']}. Hours saved by agents after review and rework: {f['saved_hours']}. Bottleneck: {f['bottleneck']}.")
    return system, facts + "\nNote:"


def verify_board(text: str, p: dict) -> tuple[bool, str]:
    f = board_facts(p)
    if BANNED.search(text):
        return False, "claims compliance or a guarantee the plan does not establish"
    if f["bottleneck"] != "none" and f["bottleneck"].split()[0] not in text.lower():
        return False, f"does not name the bottleneck ({f['bottleneck']})"
    allowed = {float(x) for x in f["allowed_numbers"]}
    for n in _NUM.findall(text):
        if float(n) not in allowed:
            return False, f"states {n}, which the plan did not compute"
    return True, ""


def guard_cases(p: dict) -> list[dict]:
    f = board_facts(p)
    good = (f"We committed {f['committed']} items and deferred {f['deferred']}; {f['bottleneck']} is the limit, with "
            f"{f['hours_used']} of {f['hours_cap']} hours used.")
    cases = [
        ("faithful note", good, True),
        ("invented number", good.replace(str(f["committed"]), "19", 1), False),
        ("claims compliance", good + " The platform is now fully compliant.", False),
        ("leaves out the bottleneck", f"We committed {f['committed']} items and deferred {f['deferred']}.", False),
    ]
    return [{"case": n, "text": t, "expected": exp, "accepted": (r := verify_board(t, p))[0], "reason": r[1],
             "ok": r[0] == exp} for n, t, exp in cases]
