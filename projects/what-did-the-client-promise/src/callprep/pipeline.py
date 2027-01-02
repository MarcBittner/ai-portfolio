"""From the first reading of two calls to the promises that may stand in a coach's list."""

from datetime import date

from callprep import checks, dates, model

ITEM_TEXT = ("quote", "what", "claim", "kind", "subject", "change")


def _clean(item):
    """A model's answer is input like any other: wrong types are refused, not trusted."""
    if not isinstance(item, dict):
        return None
    out = {name: str(item.get(name) or "").strip()[:300] for name in ITEM_TEXT}
    for name in ("call", "turn", "of", "count"):
        value = item.get(name)
        out[name] = value if type(value) is int else None
    out["change"] = out["change"] if out["change"] in ("new", "moved", "kept", "dropped") else "new"
    return out


def _proof(call, turn, quote=""):
    return {
        "exact": quote if quote and quote in turn["text"] else turn["text"],
        "call_id": call["call_id"],
        "call_date": call["date"],
        "turn_no": turn["turn_no"],
        "start_ms": turn["start_ms"],
        "speaker": turn["speaker"],
        "role": turn["role"],
        "quote": turn["text"],
    }


def _turn(call, number):
    return next((t for t in call["turns"] if t["turn_no"] == number), None)


def judge(item, call):
    """(refusal, proofs, the sentences that set the date) for one proposed record, by the rules alone."""
    turn = _turn(call, item["turn"])
    if not turn or not item["quote"] or item["quote"] not in turn["text"]:
        return ("not_there", "These words are not in that turn."), [], []
    said = checks.sentences_around(turn["text"], item["quote"])

    if turn["role"] == "coach":
        reply = _turn(call, turn["turn_no"] + 1)
        if not reply or reply["role"] != "client":
            return ("nod", "The coach said this. {first} did not answer it."), [_proof(call, turn, item["quote"])], []
        refusal = checks.accepts(said, reply["text"])
        return refusal, [_proof(call, turn, item["quote"]), _proof(call, reply)], [reply["text"], said]

    before = _turn(call, turn["turn_no"] - 1)
    asked = before if before and before["role"] == "coach" and checks.answers_the_coach(turn["text"]) else None
    proofs = ([_proof(call, asked)] if asked else []) + [_proof(call, turn, item["quote"])]
    if item["change"] == "dropped":
        refusal = None if checks.re.search(checks.DROP, checks.norm(said)) else (
            "not_firm", "Nothing in these words drops it.")
    elif item["change"] == "kept":
        found = checks.re.search(checks.SAID_DONE, checks.norm(said))
        refusal = checks._hedged(said) or (None if found else ("not_firm", "These words do not say it is done."))
    else:
        refusal = checks.own_words(said)
        # "Yes, Friday." answers the coach: the firmness is in the yes.
        if refusal and refusal[0] == "not_firm" and asked:
            refusal = None
    return refusal, proofs, [said] + ([asked["text"]] if asked else [])


def _find_due(texts, day):
    for text in texts:
        found = dates.due(text, day)
        if found:
            return found
    return None


def _earlier(records, item, index_of, call_number):
    """The listed promise that a change is about."""
    target = index_of.get(item["of"])
    if target and target["call"] < call_number:
        return target
    alike = [r for r in records if r["call"] < call_number and r["kind"] == item["kind"] != "other"]
    return alike[0] if len(alike) == 1 else None


def run(first_name, calls, items, second_reading):
    """calls: oldest first. items: the first reading. second_reading(claim, number, call, turn_no) -> verdict."""
    records, ask_her, left_out, index_of = [], [], [], {}
    ordered = sorted(
        ((n, c) for n, c in enumerate((_clean(i) for i in items)) if c and c["call"] in range(1, len(calls) + 1)),
        key=lambda pair: (pair[1]["call"], pair[1]["turn"] or 0),
    )
    for position, item in ordered:
        number = item["call"]
        call = calls[number - 1]
        day = date.fromisoformat(call["date"])
        refusal, proofs, dated = judge(item, call)
        target = _earlier(records, item, index_of, number) if item["change"] != "new" else None
        if not refusal and item["change"] in ("kept", "dropped") and not target:
            refusal = ("no_target", "Nothing was promised that this could change.")
        verdict = None
        if not refusal:
            verdict = second_reading(item["claim"], number, call, item["turn"])
            if verdict == "not_supported":
                refusal = ("second_reading", "A second reading did not find this in the words.")
        if refusal:
            turn = _turn(call, item["turn"])
            left_out.append(
                {
                    "what": item["what"],
                    "why": refusal[0],
                    "reason": refusal[1].replace("{first}", first_name),
                    "quote": item["quote"],
                    "quote_stands": bool(turn and item["quote"] and item["quote"] in turn["text"]),
                    "proofs": proofs,
                    "call": number,
                }
            )
            continue

        found = _find_due(dated, day)
        due_words, due = found if found else (None, None)
        entry = {
            "change": item["change"] if target else "new",
            "call": number,
            "call_date": call["date"],
            "due_words": due_words,
            "due": due.isoformat() if due else None,
            "count": item["count"],
            "proofs": proofs,
        }
        if verdict != "supported":
            ask_her.append({"what": item["what"], "kind": item["kind"], **entry})
            continue
        if target:
            if entry["change"] == "moved":
                target["due"], target["due_words"] = entry["due"], entry["due_words"]
                target["moved"] = True
            else:
                target[entry["change"]] = True
            target["history"].append(entry)
            index_of[position] = target
            continue
        record = {
            "what": item["what"],
            "kind": item["kind"],
            "subject": item["subject"],
            "call": number,
            "first_said": call["date"],
            "due": entry["due"],
            "due_words": entry["due_words"],
            "count": item["count"],
            "moved": False,
            "kept": False,
            "dropped": False,
            "history": [entry],
        }
        records.append(record)
        index_of[position] = record
    return {"promises": records, "ask_her": ask_her, "left_out": left_out}


def recorded_second_reading(claim, number, call, turn_no):
    answer = model.recorded(model.second_prompt(claim, number, call, turn_no))
    verdict = answer.get("verdict")
    return verdict if verdict in ("supported", "not_supported") else "cannot_tell"


def read_calls(client, first, calls):
    """Both readings, from the recordings, then the rules."""
    items = model.recorded(model.first_prompt(client, first, calls)).get("items", [])
    return run(first, calls, items, recorded_second_reading)
