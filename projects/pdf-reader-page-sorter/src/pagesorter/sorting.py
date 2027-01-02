"""Picks a reader for each page from what the file itself holds. The AI reader is never asked."""

import re

# Set on the thirty practice pages only.
SCAN_SHARE = 0.7  # a picture this large is the page itself
FAINT_INK = 150  # darkest strokes lighter than this cannot be read
ODD_WORDS = 0.15  # share of words mixing letters with digits or signs
VOWELS = 0.27  # English has about 38 vowels in 100 letters
GAP = 9  # points of white that separate two cells
CELL_WORDS = 5  # longer pieces of a line are running text, not cells
BESIDE = 40  # points between a drawing and the figure it changes

NUMBER = re.compile(r"\d")
ODD = re.compile(r"[A-Za-z][0-9@!+$][A-Za-z]|[A-Za-z][@!+]|^[@!+0-9]+[A-Za-z]{2}")


def _lines(words):
    lines = []
    for word in sorted(words, key=lambda w: (w[3], w[1])):
        if lines and abs(word[3] - lines[-1][0][3]) <= 3:
            lines[-1].append(word)
        else:
            lines.append([word])
    return [sorted(line, key=lambda w: w[1]) for line in lines]


def _chunks(line):
    chunks = [[line[0]]]
    for word in line[1:]:
        if word[1] - chunks[-1][-1][2] > GAP:
            chunks.append([word])
        else:
            chunks[-1].append(word)
    return chunks


def _cluster(values, tolerance=6):
    found = []
    for value in sorted(values):
        if not found or value - found[-1] > tolerance:
            found.append(value)
    return found


def _column_of(x, columns):
    return min(range(len(columns)), key=lambda i: abs(columns[i] - x))


def _as_table(rows):
    """rows: lists of (x0, text). Gives columns, cells by row, and whether the first row is a heading."""
    columns = _cluster([x for row in rows for x, _ in row])
    cells = []
    for row in rows:
        line = [""] * len(columns)
        for x, text in row:
            line[_column_of(x, columns)] = text
        cells.append(line)
    return {"columns": columns, "cells": cells, "heading": not any(NUMBER.search(c) for c in cells[0])}


def _ruled_table(page):
    boxes = sorted({tuple(round(v) for v in box) for box in page["boxes"]}, key=lambda b: (b[1], b[0]))
    if len(boxes) < 4 or len(_cluster([b[1] for b in boxes], 3)) < 2:
        return None
    rows = []
    for box in boxes:
        inside = [
            w[0]
            for w in page["words"]
            if box[0] <= (w[1] + w[2]) / 2 <= box[2] and box[1] <= (w[3] + w[4]) / 2 <= box[3]
        ]
        if not rows or abs(box[1] - rows[-1][0]) > 3:
            rows.append((box[1], []))
        rows[-1][1].append((box[0], " ".join(inside)))
    table = _as_table([row for _, row in rows])
    table["top"] = boxes[0][1]
    table["ruled"] = True
    table["empty"] = sum(1 for row in rows for _, text in row[1] if not text)
    return table


def _bare_table(page):
    """A table with no lines around its cells is only words standing under each other."""
    best, run = [], []
    for line in [*_lines(page["words"]), None]:
        chunks = _chunks(line) if line else []
        if len(chunks) >= 2 and all(len(c) <= CELL_WORDS for c in chunks):
            run.append((line[0][3], [(c[0][1], " ".join(w[0] for w in c)) for c in chunks]))
            continue
        figures = sum(1 for _, row in run for _, text in row if NUMBER.search(text))
        if len(run) >= 3 and figures >= 2 and len(run) > len(best):
            best = run
        run = []
    if not best:
        return None
    table = _as_table([row for _, row in best])
    table["top"] = best[0][0]
    table["ruled"] = False
    table["empty"] = sum(1 for row in table["cells"] for cell in row if not cell)
    return table


def _side_by_side(table):
    body = table["cells"][1:] if table["heading"] else table["cells"]
    kinds = []
    for i in range(len(table["columns"])):
        filled = [row[i] for row in body if row[i]]
        kinds.append("figure" if sum(bool(NUMBER.search(c)) for c in filled) * 2 > len(filled) else "name")
    return any(a == "figure" and b == "name" for a, b in zip(kinds, kinds[1:], strict=False))


def _drawing_beside_figure(page):
    for image in page["images"]:
        x0, top, x1, bottom = image["box"]
        if image["share"] >= SCAN_SHARE:
            continue
        for text, wx0, wx1, wtop, wbottom in page["words"]:
            if NUMBER.search(text) and top <= (wtop + wbottom) / 2 <= bottom and x0 - BESIDE <= wx1 and wx0 <= x1:
                return text
    return None


def sort_page(page):
    """One page on its own: which reader, why in plain words, and the value that decided it."""
    words = [w[0] for w in page["words"]]
    cover = max((i["share"] for i in page["images"]), default=0)
    if cover >= SCAN_SHARE:
        ink = max(i["ink"] for i in page["images"] if i["ink"] is not None)
        if ink > FAINT_INK:
            return (
                "person",
                "A scan so faint that no reader can be trusted with its figures.",
                f"darkest strokes are grey {ink} of 255; the limit is {FAINT_INK}",
            )
        measure = f"one picture covers {cover:.0%} of the page; {len(words)} words of text in the file"
        if not words:
            return "ai", "A scan: the file holds a picture of the page and no text.", measure
        odd = sum(bool(ODD.search(w)) for w in words) / len(words)
        if odd > ODD_WORDS:
            return (
                "ai",
                "A scan with a poor hidden text layer: the words in the file are misspelled.",
                f"{odd:.0%} of the words mix letters with digits or signs",
            )
        return "ai", "A scan: what was added by hand is only in the picture.", measure
    letters = [c for c in "".join(words).lower() if c.isalpha()]
    vowels = sum(c in "aeiou" for c in letters) / len(letters) if letters else 0
    if len(letters) >= 60 and vowels < VOWELS:
        return (
            "ai",
            "The letters come out wrong: the font in the file does not say which letter is which.",
            f"{vowels:.0%} of the letters are vowels; English text has about 38%",
        )
    changed = _drawing_beside_figure(page)
    if changed:
        return "ai", "Something is drawn right beside a figure, maybe a change by hand.", f"beside the figure {changed}"
    table = _ruled_table(page)
    if table and table["empty"]:
        return (
            "ai",
            "A table with lines and empty cells: plain text closes the gap and a figure slides to the next column.",
            f"{table['empty']} empty cells",
        )
    if table:
        return "text", "A table with lines and every cell filled: each figure stays with its row.", "0 empty cells"
    table = _bare_table(page)
    if table and _side_by_side(table):
        return (
            "ai",
            "Two lists side by side, no lines drawn: plain text would mix them up.",
            f"{len(table['columns'])} columns, names and figures taking turns",
        )
    if table and table["empty"]:
        return (
            "ai",
            "A table with no lines and gaps in it: plain text would move figures under the wrong heading.",
            f"{len(table['columns'])} columns, {table['empty']} empty cells",
        )
    if table:
        return (
            "text",
            "A table with no lines, every row full: plain text keeps each figure with its row.",
            f"{len(table['columns'])} columns, 0 empty cells",
        )
    return "text", "Clean text that the file itself holds.", f"{len(words)} words, {vowels:.0%} vowels"


def _continues(before, page):
    """Does the page open with a table that has the columns of the one before and no heading?"""
    first = _ruled_table(before) or _bare_table(before)
    then = _ruled_table(page) or _bare_table(page)
    if not first or not then or then["heading"] or not page["words"]:
        return None
    if then["top"] - min(w[3] for w in page["words"]) > 3:
        return None
    a, b = first["columns"], then["columns"]
    if len(a) != len(b) or len(a) < 3 or any(abs(x - y) > 4 for x, y in zip(a, b, strict=True)):
        return None
    return len(a)


def sort_document(pages):
    results = []
    for number, page in enumerate(pages):
        reader, reason, measure = sort_page(page)
        result = {"reader": reader, "reason": reason, "measure": measure, "joined": False}
        columns = _continues(pages[number - 1], page) if number else None
        if columns:
            result.update(
                reader="ai",
                joined=True,
                reason="A table that goes on from the page before, without its heading. The two stay together.",
                measure=f"the same {columns} column positions, no heading row",
            )
            results[-1].update(
                reader="ai",
                reason="A table that goes on over the next page. The two pages stay together.",
                measure=f"{columns} columns carry on overleaf",
            )
        results.append(result)
    return results


def units(results):
    """The pages that must travel together."""
    groups = []
    for number, result in enumerate(results):
        if result["joined"]:
            groups[-1].append(number)
        else:
            groups.append([number])
    return groups
