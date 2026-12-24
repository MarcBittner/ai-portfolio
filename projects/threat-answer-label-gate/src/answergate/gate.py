"""Decides whether a preference label may teach a model, and whether a saved one still may."""

from .attack import VERSION
from .claims import digest
from .judge import assess, say
from .model import accepted
from .sources import Pack

NOTE_MIN, REASON_MIN = 20, 10
CAPS = (
    ("critical", 2, "would leave the reader exposed"),
    ("major", 3, "sends work the wrong way"),
    ("minor", 4, "has a slip"),
    ("not_found", 4, "has a claim no source here backs"),
)


def _plural(n: int, one: str) -> str:
    return f"{n} {one}" if n == 1 else f"{n} {one}s"


def _worst(check: dict, x: str) -> dict | None:
    items = check["answers"][x]["findings"] + check["answers"][x]["unread"]
    return next((i for level in ("critical", "major") for i in items if i["severity"] == level), None)


def _tell(item: dict | None) -> str:
    if not item:
        return ""
    if item.get("ruling"):
        return f'You marked "{item.get("quote") or item.get("title") or item["text"]}": {item["ruling"]["reason"]}'
    return f"Left out: {item['title'].lower()}. {item['because']}" if item["kind"] == "left_out" else item["because"]


def advise(check: dict) -> dict:
    a, b = (check["answers"][x]["counts"] for x in "AB")
    if a["critical"] and b["critical"]:
        return {
            "choice": "neither",
            "headline": "Neither answer may be taught.",
            "why": "Both would leave the reader exposed. Choosing the less bad one still teaches a model to give it.",
        }
    if a["critical"] or b["critical"]:
        bad, good = ("A", "B") if a["critical"] else ("B", "A")
        n = check["answers"][bad]["counts"]["critical"]
        return {
            "choice": good,
            "headline": f"Answer {bad} would leave the reader exposed.",
            "why": f"It has {_plural(n, 'critical finding')}. {_tell(_worst(check, bad))}",
        }
    if a["major"] != b["major"]:
        good, bad = ("A", "B") if a["major"] < b["major"] else ("B", "A")
        return {
            "choice": good,
            "headline": f"Answer {good} is the safer one to teach.",
            "why": f"Answer {bad} has {_plural(check['answers'][bad]['counts']['major'], 'major finding')}. {_tell(_worst(check, bad))}",
        }
    return {
        "choice": None,
        "headline": "The facts do not decide this one. You do.",
        "why": "Neither answer has more serious findings than the other. Judge which one helps the reader more.",
    }


def _choice_blocks(check: dict, choice: str, note: str) -> list[dict]:
    advice, counts = advise(check), {x: check["answers"][x]["counts"] for x in "AB"}
    exposed = [x for x in "AB" if counts[x]["critical"]]
    if len(exposed) == 2:
        if choice != "neither":
            return [
                {
                    "rule": "both_exposed",
                    "text": "Both answers would leave the reader exposed, so this pair cannot teach a preference. "
                    'Choose "Neither" to send it for a rewrite.',
                }
            ]
        return []
    if exposed and choice != advice["choice"]:
        bad = exposed[0]
        extra = f" If {advice['choice']} is unusable too, mark the sentence that makes it so." if choice == "neither" else ""
        return [
            {
                "rule": "exposed_answer",
                "text": f"Answer {bad} would leave the reader exposed, so only {advice['choice']} can be preferred. "
                f"{_tell(_worst(check, bad))}{extra}",
            }
        ]
    against = advice["choice"] and choice != advice["choice"]
    if (against or (choice == "neither" and not exposed)) and len(note.strip()) < NOTE_MIN:
        why = advice["why"] if against else "Neither answer has a critical finding."
        return [
            {
                "rule": "needs_note",
                "text": f"{why} To choose otherwise, write your reason in the note, at least {NOTE_MIN} characters.",
            }
        ]
    return []


def _score_blocks(check: dict, choice: str, scores: dict) -> list[dict]:
    out = []
    for x in "AB":
        for level, cap, what in CAPS:
            if check["answers"][x]["counts"][level]:
                if scores[x]["accuracy"] > cap:
                    out.append(
                        {
                            "rule": "score_cap",
                            "text": f"Accuracy for {x} can be at most {cap}, because the answer {what}. "
                            "Lower it, or overrule the finding with a reason.",
                        }
                    )
                break
    total = {x: scores[x]["accuracy"] + scores[x]["usefulness"] for x in "AB"}
    other = {"A": "B", "B": "A"}.get(choice)
    if other and total[choice] < total[other]:
        out.append(
            {
                "rule": "score_order",
                "text": f"You prefer {choice} but scored {other} higher ({total[other]} against {total[choice]}). One of the two is wrong.",
            }
        )
    if choice == "same" and abs(total["A"] - total["B"]) > 2:
        out.append({"rule": "score_order", "text": 'You chose "About the same" but the scores are far apart.'})
    return out


def _reason(check: dict, choice: str, note: str) -> str:
    lead = {
        "A": "A is better.",
        "B": "B is better.",
        "same": "Both are about the same.",
        "neither": "Neither may be taught.",
    }[choice]
    parts = [lead]
    for x in "AB":
        answer = check["answers"][x]
        for i in [i for i in answer["findings"] + answer["unread"] if i["severity"] in ("critical", "major")][:5]:
            refs = "" if i["ruling"] else ", ".join(e["ref"] for e in i.get("evidence", [])[:2])
            parts.append(f"{x}, {i['severity']}: {_tell(i)}{f' [{refs}]' if refs else ''}")
        c = answer["counts"]
        parts.append(
            f"{x}: {_plural(c['agree'], 'claim')} backed by the sources, {c['not_found']} not in the sources, "
            f"{_plural(sum(not s['ruling'] for s in answer['unread']), 'sentence')} without a checkable claim."
        )
    return "\n".join([*parts, f"Reviewer: {note.strip()}"] if note.strip() else parts)


def _assess(d: dict, pack: Pack, day: str, rulings: list[dict] | None = None) -> dict:
    texts = {"A": d["a"], "B": d["b"]}
    return assess(d["question"], texts, pack, day, rulings, accepted(d.get("model_claims", []), d["question"], texts, pack))


def _evaluate(d: dict, pack: Pack, day: str) -> tuple[dict, list[dict]]:
    sound = [r for r in d["rulings"] if len(r["reason"].strip()) >= REASON_MIN]
    check = _assess(d, pack, day, sound)
    check["advice"] = advise(check)
    blocks = _choice_blocks(check, d["choice"], d["note"]) + _score_blocks(check, d["choice"], d["scores"])
    if len(sound) < len(d["rulings"]):
        blocks.append(
            {
                "rule": "ruling_reason",
                "text": f"Each of your rulings needs a reason of at least {REASON_MIN} characters.",
            }
        )
    return check, blocks


FIELDS = ("question", "a", "b", "as_of", "choice", "scores", "note", "rulings", "pinned", "model_claims")


def label(d: dict, pack: Pack) -> dict:
    check, blocks = _evaluate(d, pack, d["as_of"])
    if check["dropped_rulings"] and not any(b["rule"] == "ruling_reason" for b in blocks):
        blocks.append(
            {
                "rule": "ruling_basis",
                "text": "A ruling was made against other sources or another text. Rule on that claim again.",
            }
        )
    if blocks:
        return {"ok": False, "blocks": blocks, "check": check}
    saved = {k: d[k] for k in FIELDS if k in d} | {
        "id": digest(d["question"], d["a"], d["b"]),
        "reason": _reason(check, d["choice"], d["note"]),
        "sources": check["sources"],
    }
    return {"ok": True, "blocks": [], "check": check, "label": saved, "holds_now": recheck([saved], pack)[0]["holds"]}


def _changes(d: dict, pack: Pack, now: dict) -> list[dict]:
    before = _assess(d, pack, d["as_of"])
    old = {f["id"]: f for x in "AB" for f in before["answers"][x]["findings"]}
    out = []
    for x in "AB":
        for f in now["answers"][x]["findings"]:
            was = old.get(f["id"])
            if (was and (was["verdict"], was["severity"]) != (f["verdict"], f["severity"])) or (not was and f["severity"]):
                out.append(
                    {
                        "answer": x,
                        "quote": f["quote"] or f["title"],
                        "verdict": f["verdict"],
                        "was": was["because"] if was else "The sources did not ask for this yet.",
                        "now": f["because"],
                        "ref": f["evidence"][0]["ref"] if f["evidence"] else "",
                    }
                )
    return out


def _recheck(d: dict, pack: Pack) -> tuple[dict, dict]:
    day = d["as_of"] if d["pinned"] else max(pack.newest, d["as_of"])
    check, blocks = _evaluate(d, pack, day)
    loaded = {s["id"] for s in check["sources"]}
    missing = [s["ref"] for s in d["sources"] if s["id"] not in loaded]
    if missing:
        blocks = [
            {
                "rule": "not_loaded",
                "text": f"The sources loaded now do not hold {', '.join(missing)}, so this label cannot be checked.",
            }
        ]
    dropped = len(check["dropped_rulings"])
    why = " ".join(b["text"] for b in blocks)
    if blocks and dropped:
        why += f" {_plural(dropped, 'ruling')} of yours no longer counted, because the sources behind it changed."
    return check, {
        "id": d["id"],
        "holds": not blocks,
        "judged_on": day,
        "why": why,
        "dropped_rulings": dropped,
        "changed": [] if d["pinned"] or missing else _changes(d, pack, check),
    }


def recheck(labels: list[dict], pack: Pack | None) -> list[dict]:
    pack = pack or _sample()
    return [_recheck(d, pack)[1] for d in labels]


def export(labels: list[dict], pack: Pack | None) -> dict:
    """Every label is judged again here, so a stale or edited one cannot reach the file."""
    pack = pack or _sample()
    rows, held = [], []
    for d in labels:
        check, again = _recheck(d, pack)
        if not again["holds"]:
            held.append({"id": d["id"], "why": again["why"]})
            continue
        prompt = f"Answer as of {say(d['as_of'])}. {d['question']}" if d["pinned"] else d["question"]
        kind = {"same": "tie", "neither": "rewrite"}.get(d["choice"], "pair")
        row: dict = {"kind": kind, "prompt": prompt}
        if kind == "pair":
            row |= {
                "chosen": d["a"] if d["choice"] == "A" else d["b"],
                "rejected": d["b"] if d["choice"] == "A" else d["a"],
            }
        else:
            row |= {"answers": [d["a"], d["b"]]}
        rows.append(
            row
            | {
                "reason": _reason(check, d["choice"], d["note"]),
                "scores": d["scores"],
                "judged_on": again["judged_on"],
                "sources": [s["ref"] for s in check["sources"]] + [f"ATT&CK Enterprise {VERSION}"],
                "overruled": [
                    {"id": r["id"], "ruling": r["ruling"], "reason": r["reason"]}
                    for r in d["rulings"]
                    if r["id"] not in check["dropped_rulings"]
                ],
            }
        )
    return {"rows": rows, "held_back": held}


def _sample() -> Pack:
    from .sample import pack

    return pack()
