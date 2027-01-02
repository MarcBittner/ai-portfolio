"""A model says which passages are not the speaker's own. Code accepts a mark only when it can be checked."""

from ninedrafts import words

HOW = ("read_aloud", "repeating", "what_if", "joke", "question")
NEAR = 6


def named(show, said):
    """The person of the show that a name or a role stands for, if that person occurs in it."""
    wanted = str(said or "").strip().lower()
    heard = " ".join(line.text for line in show.lines).lower()
    speakers = {line.speaker for line in show.lines}
    for person in show.people:
        names = [person["name"], *person["aliases"]]
        if wanted in [n.lower() for n in names] and (
                person["name"] in speakers or any(n.lower() in heard for n in names)):
            return person["name"]
    return None


def stands(show, quote, line_id):
    """The proving words stand at the line the model says."""
    if not isinstance(line_id, int) or not 1 <= line_id <= len(show.lines):
        return False
    part = words.tokens(str(quote or ""))
    have = [w for line in show.lines[line_id - 1: line_id + 1] for w in words.tokens(line.text)]
    return len(part) >= 2 and bool(words.run(have, part))


def _refusal(show, mark):
    size = len(show.lines)
    first, last = mark.get("first"), mark.get("last")
    if mark.get("how") not in HOW:
        return "unknown kind"
    if not isinstance(first, int) or not 1 <= first <= size:
        return "no first line"
    if last is not None and not (isinstance(last, int) and first <= last <= size):
        return "bad last line"
    proof_line = mark.get("proof_line")
    if not stands(show, mark.get("proof"), proof_line) or not first - 4 <= proof_line <= (last or first) + 3:
        return "its proving words are not there"
    if not named(show, mark.get("owner")):
        return "nobody of this show has that name"
    return None


def _open(show, first, last):
    """A passage ends when the speaker is heard again in their own voice."""
    if last is None:
        return True
    speaker = show.lines[first - 1].speaker
    return not any(line.speaker == speaker for line in show.lines[last: last + NEAR])


def accept(show, found):
    accepted, refused = [], []
    for mark in found:
        reason = _refusal(show, mark)
        if reason:
            refused.append({**mark, "reason": reason})
            continue
        entry = {**mark, "owner": named(show, mark["owner"]), "open": _open(show, mark["first"], mark.get("last"))}
        if entry.get("stance") and not stands(show, entry.get("stance_proof"), entry.get("stance_line")):
            entry.pop("stance")
        accepted.append(entry)
    return accepted, refused


def _turn_end(show, first):
    speaker, last = show.lines[first - 1].speaker, first
    while last < len(show.lines) and show.lines[last].speaker == speaker:
        last += 1
    return last


def _unclear(show, first, last):
    for line in show.lines[first - 1:last]:
        line.how, line.owner = "unclear", line.speaker


def apply(show, found):
    show.accepted, show.refused = accept(show, found)
    spans = []
    for mark in show.accepted:
        last = mark.get("last") or _turn_end(show, mark["first"])
        spans.append((mark["first"], last, mark))
    # The outer passage first, so that a quotation inside a letter keeps its own owner.
    spans.sort(key=lambda s: s[0] - s[1])
    for first, last, mark in spans:
        for line in show.lines[first - 1:last]:
            line.how = "unclear" if mark["open"] else mark["how"]
            line.owner = mark["owner"]
    for index, (a1, b1, one) in enumerate(spans):
        for a2, b2, two in spans[index + 1:]:
            if a2 <= b1 and a1 <= b2:
                nested = a1 <= a2 and b2 <= b1
                same = (a1, b1) == (a2, b2) and (one["owner"], one["how"]) != (two["owner"], two["how"])
                if not nested or same:
                    _unclear(show, min(a1, a2), max(b1, b2))
    for mark in show.refused:
        first, last = mark.get("first"), mark.get("last")
        if isinstance(first, int) and 1 <= first <= len(show.lines):
            end = last if isinstance(last, int) and first <= last <= len(show.lines) else _turn_end(show, first)
            _unclear(show, first, end)
