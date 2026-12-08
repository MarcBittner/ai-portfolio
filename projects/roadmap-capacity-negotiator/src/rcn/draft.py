import re

PROMISE = ("will deliver", "guarantee", "guaranteed", "definitely", "promise", "by friday", "asap", "immediately")
INTAKE_SYSTEM = ("Classify an engineering request for a data-replication platform. Teams: connectors (sources, destinations, capture), "
                 "runtime (checkpoints, recovery, backfill, encryption), control (console, API, billing, roles), transforms (SQL "
                 "derivations), ai (model-based features). Sizes: S small, M medium, L large. Reply exactly in this form and nothing "
                 "else: team=connectors; size=M")
REPLY_SYSTEM = ("You write one short sentence from an engineering head to the person who made a request that is not committed this "
                "quarter. Start with their function name followed by a comma. Say it is deferred to next quarter and why, using only the "
                "facts. Do not promise a date.")
BOARD_SYSTEM = ("You write two short sentences for a board update from the engineering head. Use only the facts given. State what is "
                "committed, what is deferred, any reliability hold, and the hiring decision.")


def reply_facts(item: dict, budget: dict) -> str:
    return (f"{item['source']} asked for {item['title']} ({item['weeks']} weeks, ${item['arr']}k at stake). Not committed: "
            f"{item['why']}. {budget['name']} has {budget['available']} feature weeks this quarter after bug fixes, on-call"
            + (f" and a {budget['slo_freeze']}-week reliability hold." if budget["slo_freeze"] else "."))


def reply_prompt(item: dict, budget: dict) -> tuple[str, str]:
    return REPLY_SYSTEM, f"Facts: {reply_facts(item, budget)}\nYour one sentence:"


def board_facts(p: dict) -> str:
    n_c = sum(i["status"] == "committed" for i in p["items"])
    n_d = len(p["items"]) - n_c
    parts = [f"Committed {n_c} requests ({p['committed_weeks']} engineer-weeks, ${p['committed_arr']}k at stake). "
             f"Deferred {n_d} requests (${p['deferred_arr']}k at stake)."]
    holds = [b for b in p["budgets"] if b["slo_freeze"]]
    if holds:
        parts.append("Reliability hold: " + ", ".join(f"{b['name']} {b['slo_freeze']} weeks" for b in holds) + ".")
    if p["blocked"]:
        parts.append("The plan is blocked by policy: " + " ".join(p["policy"]))
    h = p["hiring"]
    parts.append(f"Hiring: one hire in {h['hire_name']}." if h["hire"] else "Hiring: no hire this quarter.")
    return " ".join(parts)


def board_prompt(p: dict) -> tuple[str, str]:
    return BOARD_SYSTEM, f"Facts: {board_facts(p)}\nYour two sentences:"


def _numbers_ok(text: str, context: str) -> tuple[bool, str]:
    known = set(re.findall(r"\d+(?:\.\d+)?", context))
    for num in re.findall(r"\d+(?:\.\d+)?", text):
        if num not in known:
            return False, f"figure {num} is not in the facts"
    return True, ""


def _promises(text: str) -> tuple[bool, str]:
    low = text.lower()
    for w in PROMISE:
        if w in low:
            return False, f"promises ('{w}')"
    return True, ""


def _one_line(text: str, max_sentences: int) -> tuple[bool, str]:
    if len(re.findall(r"[.!?](?:\s|$)", text.strip())) > max_sentences:
        return False, f"more than {max_sentences} sentence(s)"
    return True, ""


def verify_reply(text: str, item: dict, budget: dict) -> tuple[bool, str]:
    text = text.strip()
    if not text.startswith(item["source"]):
        return False, f"does not start with the requester ({item['source']})"
    if not re.search(r"next quarter|not this quarter|deferred", text, re.I):
        return False, "does not say the request is deferred"
    for check in (_one_line(text, 2), _promises(text), _numbers_ok(text, reply_facts(item, budget))):
        if not check[0]:
            return check
    return True, ""


def verify_board(text: str, p: dict) -> tuple[bool, str]:
    text = text.strip()
    for check in (_one_line(text, 3), _promises(text), _numbers_ok(text, board_facts(p))):
        if not check[0]:
            return check
    low = text.lower()
    h = p["hiring"]
    negated = re.search(r"\b(no|not|without|hold off on|rather than)\b[^.]{0,25}\b(hire|hiring|headcount)\b", low)
    if h["hire"]:
        if h["hire_name"].lower() not in low:
            return False, f"hiring decision does not name {h['hire_name']}"
        if negated:
            return False, "says no hire but the plan recommends one"
    elif re.search(r"\b(hire|hiring|headcount)\b", low) and not negated:
        return False, "recommends a hire but the plan says none"
    if any(b["slo_freeze"] for b in p["budgets"]) and not re.search(r"reliab|slo", low):
        return False, "omits the reliability hold"
    if p["blocked"] and not re.search(r"block|polic|bug|deadline", low):
        return False, "omits that the plan is blocked"
    return True, ""


def guard_cases(p: dict) -> list[dict]:
    r4 = next(i for i in p["items"] if i["id"] == "R4")
    b = next(x for x in p["budgets"] if x["team"] == "connectors")
    cases = [
        ("reply: good", verify_reply("Sales, the warehouse merge is deferred to next quarter because Connectors holds 15 weeks for reliability.", r4, b), True),
        ("reply: wrong requester", verify_reply("Support, this is deferred to next quarter.", r4, b), False),
        ("reply: invented figure", verify_reply("Sales, this is deferred to next quarter; we can free 40 weeks.", r4, b), False),
        ("reply: promises a date", verify_reply("Sales, deferred to next quarter, and we guarantee it ships in week 3.", r4, b), False),
        ("reply: does not defer", verify_reply("Sales, great idea and we are on it.", r4, b), False),
        ("board: good", verify_board("Committed 6 requests and deferred 7 while Connectors holds 15 weeks for reliability; one hire in Runtime.", p), True),
        ("board: invented figure", verify_board("Committed 9 requests; one hire in Runtime; reliability hold on Connectors.", p), False),
        ("board: contradicts hiring", verify_board("Committed 6 requests, no hire in Runtime, reliability hold for Connectors.", p), False),
        ("board: omits reliability hold", verify_board("Committed 6 requests and deferred 7; one hire in Runtime.", p), False),
    ]
    return [{"case": n, "ok": r[0] == want, "accepted": r[0], "reason": r[1]} for n, r, want in cases]

