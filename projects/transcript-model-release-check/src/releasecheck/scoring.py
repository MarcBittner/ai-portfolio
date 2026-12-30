"""Standard library only, so the file runs as it is in a notebook."""

import re
from collections import Counter

NEGATIONS = {"no", "not", "never", "none", "nothing", "nobody", "neither", "nor", "without"}
_NUMBER_WORDS = (
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen "
    "eighteen nineteen twenty thirty forty fifty sixty seventy eighty ninety hundred thousand first second third "
    "fourth fifth sixth seventh eighth ninth tenth eleventh twelfth thirteenth fourteenth fifteenth sixteenth "
    "seventeenth eighteenth nineteenth twentieth thirtieth january february march april june july august september "
    "fortieth october november december"
)
NUMBERS = set(_NUMBER_WORDS.split())


def words(text: str) -> list[str]:
    return re.findall(r"[^\W_]+(?:'[^\W_]+)*", text.lower().replace("’", "'"))


def align(ref: list[str], hyp: list[str]) -> list[tuple[str, str, str]]:
    """Word alignment with the fewest edits: (kind, reference word, model word), kind in same/sub/drop/add."""
    cost = [[i + j if not i or not j else 0 for j in range(len(hyp) + 1)] for i in range(len(ref) + 1)]
    for i, r in enumerate(ref, 1):
        for j, h in enumerate(hyp, 1):
            cost[i][j] = min(cost[i - 1][j - 1] + (r != h), cost[i - 1][j] + 1, cost[i][j - 1] + 1)
    out, i, j = [], len(ref), len(hyp)
    while i or j:
        if i and j and cost[i][j] == cost[i - 1][j - 1] + (ref[i - 1] != hyp[j - 1]):
            out.append(("same" if ref[i - 1] == hyp[j - 1] else "sub", ref[i - 1], hyp[j - 1]))
            i, j = i - 1, j - 1
        elif i and cost[i][j] == cost[i - 1][j] + 1:
            out.append(("drop", ref[i - 1], ""))
            i -= 1
        else:
            out.append(("add", "", hyp[j - 1]))
            j -= 1
    return out[::-1]


def names_in(text: str) -> set[str]:
    """Capitalised words that do not open a sentence. A rough rule: a name that opens a sentence is missed."""
    found = set()
    for sentence in re.split(r"[.?!]+\s+", text):
        for token in sentence.split()[1:]:
            bare = token.strip(",.;:?!\"()")
            if bare[:1].isupper() and len(bare) > 1 and not bare.startswith("I'") and bare.lower() not in NUMBERS:
                found.update(words(bare))
    return found


def meaning_errors(reference: str, heard: str) -> list[str]:
    ref, hyp = words(reference), words(heard)

    def negations(tokens):
        return sum(t in NEGATIONS or t.endswith("n't") for t in tokens)

    def numbers(tokens):
        return Counter(t for t in tokens if t in NUMBERS or any(c.isdigit() for c in t))

    out = []
    if negations(ref) != negations(hyp):
        out.append("a 'not' was lost or added")
    if numbers(ref) != numbers(hyp):
        out.append("a number or date changed")
    if names_in(reference) - set(hyp):
        out.append("a name is wrong")
    return out


def score_segment(seg: dict, heard: dict) -> dict:
    ref, hyp = words(seg["text"]), words(heard["text"])
    pairs = align(ref, hyp)
    return {
        "words": len(ref),
        "errors": sum(k != "same" for k, _, _ in pairs),
        "wrong_speaker_words": 0 if heard["speaker"].strip().lower() == seg["speaker"].strip().lower() else len(ref),
        "meaning": meaning_errors(seg["text"], heard["text"]),
        "diff": [{"kind": k, "ref": r, "heard": h} for k, r, h in pairs],
    }


def total(rows: list[dict]) -> dict:
    n = sum(r["words"] for r in rows) or 1
    return {
        "segments": len(rows),
        "words": sum(r["words"] for r in rows),
        "wer": round(100 * sum(r["errors"] for r in rows) / n, 1),
        "speaker_error": round(100 * sum(r["wrong_speaker_words"] for r in rows) / n, 1),
        "meaning": sum(bool(r["meaning"]) for r in rows),
    }


def release_check(segments: list[dict], current: list[dict], new: list[dict], limits: dict) -> dict:
    old_rows = [score_segment(s, h) for s, h in zip(segments, current, strict=True)]
    new_rows = [score_segment(s, h) for s, h in zip(segments, new, strict=True)]
    groups = []
    for name in dict.fromkeys(s["condition"] for s in segments):
        idx = [i for i, s in enumerate(segments) if s["condition"] == name]
        groups.append(
            {"name": name, "current": total([old_rows[i] for i in idx]), "new": total([new_rows[i] for i in idx])}
        )
    before, after = total(old_rows), total(new_rows)
    reasons = []
    if after["wer"] >= before["wer"]:
        reasons.append(f"Overall word error rate did not improve ({before['wer']}% to {after['wer']}%).")
    for g in groups:
        rise = round(g["new"]["wer"] - g["current"]["wer"], 1)
        if rise > limits["max_wer_rise"]:
            reasons.append(f"{g['name']}: word error rate is up {rise} points.")
        if g["new"]["speaker_error"] > g["current"]["speaker_error"]:
            reasons.append(f"{g['name']}: more words are given to the wrong speaker.")
    pairs = zip(old_rows, new_rows, strict=True)
    fresh = [i for i, (o, n) in enumerate(pairs) if set(n["meaning"]) - set(o["meaning"])]
    if len(fresh) > limits["max_new_meaning"]:
        reasons.append(f"{len(fresh)} segment(s) have a new error that changes the meaning.")
    detail = [
        {**segments[i], "current": old_rows[i], "new": new_rows[i], "new_meaning_error": i in fresh}
        for i in range(len(segments))
    ]
    return {
        "verdict": "hold" if reasons else "ship",
        "reasons": reasons,
        "overall": {"current": before, "new": after},
        "groups": groups,
        "segments": detail,
    }
