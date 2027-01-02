"""Cuts loaded text into pieces and asks, fact by fact, what a reader of those pieces would get."""

import re

PIECE = 300


def tokens(text):
    return (len(text) + 3) // 4


def cut(text):
    """Pieces of about 300 tokens: at a sentence end where one is near, never inside a line."""
    pieces, held = [], []
    for line in text.split("\n"):
        while held and tokens("\n".join([*held, line])) > PIECE:
            ends = [i for i, x in enumerate(held) if x.rstrip().endswith((".", "!", "?"))]
            stop = ends[-1] + 1 if ends and tokens("\n".join(held[: ends[-1] + 1])) >= PIECE // 2 else len(held)
            pieces.append("\n".join(held[:stop]))
            held = held[stop:]
        held.append(line)
    if held:
        pieces.append("\n".join(held))
    return pieces


def _norm(text):
    return " ".join(text.lower().split())


def _words(text):
    return set(re.findall(r"[\w%.-]+", text.lower()))


def _has(phrase, text):
    return re.search(rf"(?<![\w.,]){re.escape(_norm(phrase))}(?!\w|[.,]\d)", _norm(text)) is not None


def _tables(piece):
    rows = []
    for line in [*piece.split("\n"), ""]:
        if line.startswith("|"):
            rows.append([c.strip() for c in line.strip().strip("|").split("|")])
        elif rows:
            yield rows
            rows = []


def _in_table(fact, piece):
    found = set()
    for rows in _tables(piece):
        header = rows[0]
        wanted = [i for i, h in enumerate(header) if _norm(h) == _norm(fact["col"])]
        wanted = wanted or [i for i, h in enumerate(header) if _words(fact["col"]) <= _words(h)]
        for row in rows[1:]:
            for at, name in enumerate(row):
                column = next((i for i in wanted if i > at), None)
                if _norm(name) != _norm(fact["row"]) or column is None:
                    continue
                cells = [re.sub(r"\(replaces[^)]*\)", "", c) for c in row]
                cell = cells[column] if column < len(cells) else ""
                if _has(fact["value"], cell):
                    found.add("through")
                elif cell.strip() or any(_has(fact["value"], c) for c in cells[at + 1 :]):
                    found.add("wrong")
    return found


def _in_plain_rows(fact, piece):
    """Plain text has no cells: the n-th figure after the row name is read as the n-th column."""
    columns = fact["columns"]
    lines = [_norm(x) for x in piece.split("\n") if not x.startswith("|")]
    found, heading = set(), False
    for line in lines:
        if _words(fact["col"]) <= _words(line) and _words(columns[0]) <= _words(line):
            heading = True
            continue
        at = re.search(rf"(?<![\w]){re.escape(_norm(fact['row']))}(?![\w])", line)
        if not heading or not at:
            continue
        before = line[: at.start()].split()
        if before and not re.search(r"\d", before[-1]):
            continue
        # a name in the middle of the line belongs to the second of two lists side by side
        own = len(columns) // 2 if before else 0
        place = columns.index(fact["col"]) - own - 1
        tail = line[at.end() :].split()
        value = _norm(fact["value"])
        if 0 <= place < len(tail) and tail[place] == value:
            found.add("through")
        elif value in tail or 0 <= place < len(tail):
            found.add("wrong")
    return found


def _in_sentences(fact, piece):
    found = set()
    for sentence in re.split(r"(?<=[.!?])\s+", _norm(piece)):
        if _has(fact["row"], sentence) and _has(fact["col"], sentence):
            if _has(fact["value"], sentence):
                found.add("through")
            elif re.search(r"\d", sentence):
                found.add("wrong")
    return found


def judge(fact, pieces):
    """'through' with the right row and column, 'wrong' paired with something else, or 'missing'."""
    found = set()
    for piece in pieces:
        if fact["columns"]:
            found |= _in_table(fact, piece) | _in_plain_rows(fact, piece)
        else:
            found |= _in_sentences(fact, piece)
    return "through" if "through" in found else "wrong" if "wrong" in found else "missing"
