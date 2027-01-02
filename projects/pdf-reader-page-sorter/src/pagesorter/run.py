"""One press of the button: sort every page, send what the chosen way sends, cut, and count the facts."""

import json
import re
from functools import cache
from pathlib import Path

from pagesorter import counting, sorting

DATA = Path(__file__).parent / "data"
PRICE = 0.01  # US dollars a page, Bedrock Data Automation standard output, list price read 2027-01-01
MILLION = 1_000_000
MODES = ("every", "documents", "pages")


@cache
def load(name):
    return json.loads((DATA / f"{name}.json").read_text())


def figures(text):
    return {n.replace(",", "") for n in re.findall(r"\d+(?:[.,]\d+)*", text)}


def _number(cell):
    plain = re.sub(r"\(replaces[^)]*\)|[^\d.]", "", cell)
    return float(plain) if re.fullmatch(r"\d+(\.\d+)?", plain) else None


def check(reading, file_text):
    """Why a reading may not be loaded, or None. file_text is None where the file holds no text to compare with."""
    if not reading["legible"]:
        return "The AI reader could not read this page."
    for block in reading["blocks"]:
        if block["type"] != "table":
            continue
        for row in block["rows"]:
            if not row or not row[0].lower().startswith("total"):
                continue
            above = block["rows"][: block["rows"].index(row)]
            for i, cell in enumerate(row[1:], 1):
                parts = [_number(r[i]) for r in above if i < len(r)]
                if _number(cell) is not None and abs(sum(p for p in parts if p) - _number(cell)) > 0.005:
                    return "A total in the reading does not add up."
    if file_text is not None:
        seen = figures(file_text)
        for figure in sorted(figures(markdown(reading))):
            if figure not in seen and not _drawn_by_hand(figure, reading):
                return f"The reading has the figure {figure}, which is not in the text of the file."
    return None


def _drawn_by_hand(figure, reading):
    """A hand-written figure is not in the file's text; the printed one it replaces is."""
    cells = [c for b in reading["blocks"] if b["type"] == "table" for row in b["rows"] for c in row]
    return any("(replaces" in c and figure in figures(c.split("(replaces")[0]) for c in cells)


def markdown(reading):
    lines = []
    for block in reading["blocks"]:
        if block["type"] == "text":
            lines.append(block["text"])
        else:
            rows = ([block["header"]] if block["header"] else []) + block["rows"]
            # the empty line ends the table, so that the next one keeps its own heading
            lines += [*("| " + " | ".join(row) + " |" for row in rows), ""]
    return "\n".join(lines)


def planted(key, reading):
    """The recorded readings with the three mistakes put in by hand, each marked on the page."""
    mistake = load("planted").get(key)
    if not mistake:
        return reading, None
    reading = json.loads(json.dumps(reading))
    for block in reading["blocks"]:
        if block["type"] == "table":
            block["rows"] = [mistake["new"] if row == mistake["old"] else row for row in block["rows"]]
    return reading, mistake["what"]


def files_for(mode, results):
    """One document as files for the two readers: lists of page numbers."""
    numbers = list(range(len(results)))
    if mode == "every":
        return [numbers], []
    if mode == "documents":
        return ([numbers], []) if any(r["reader"] == "ai" for r in results) else ([], [numbers])
    if mode == "free":
        return [], [numbers]
    ai = [u for u in sorting.units(results) if any(results[i]["reader"] == "ai" for i in u)]
    rest = [i for i in numbers if results[i]["reader"] == "text" and not any(i in u for u in ai)]
    return ai, [rest] if rest else []


def _read_by_ai(doc, numbers, pages):
    """The recorded reading of one file: text to load, pages refused and why, and planted mistakes."""
    readings = load("readings")
    texts, refused, marks = [], {}, {}
    i = 0
    while i < len(numbers):
        first = numbers[i]
        pair = f"{doc}-p{first + 1}+{first + 2}"
        together = [first, first + 1] if pair in readings and first + 1 in numbers else [first]
        key = pair if len(together) == 2 else f"{doc}-p{first + 1}"
        reading, mark = planted(key, readings[key])
        scanned = any(x["share"] >= sorting.SCAN_SHARE for n in together for x in pages[n]["images"])
        why = check(reading, None if scanned else "\n".join(pages[n]["text"] for n in together))
        for n in together:
            if mark:
                marks[n] = mark
            if why:
                refused[n] = why
        if not why:
            texts.append(markdown(reading))
        i += len(together)
    return "\n".join(texts), refused, marks


def run(mode):
    papers, truth = load("pages"), load("truth")
    out, counts = [], dict(sent=0, through=0, missing=0, wrong=0, person=0, missed_ai=0, needless_ai=0)
    for doc, pages in papers.items():
        results = sorting.sort_document(pages)
        ai_files, free_files = files_for(mode, results)
        pieces, refused, marks = [], {}, {}
        for numbers in ai_files:
            text, no, mark = _read_by_ai(doc, numbers, pages)
            pieces += counting.cut(text)
            refused.update(no)
            marks.update(mark)
        for numbers in free_files:
            kept = [pages[n]["text"] for n in numbers if results[n]["reader"] != "person"]
            pieces += counting.cut("\n".join(kept))
        in_ai = {n for f in ai_files for n in f}
        for n, result in enumerate(results):
            to = "ai" if n in in_ai else "free"
            if n in refused or (to == "free" and result["reader"] == "person"):
                to = "person"
            facts = []
            for fact in truth[doc][n]["facts"]:
                outcome = "missing" if to == "person" else counting.judge(fact, pieces)
                counts[outcome] += 1
                facts.append({k: fact[k] for k in ("row", "col", "value")} | {"outcome": outcome})
            right = truth[doc][n]["right"]
            counts["sent"] += n in in_ai
            counts["person"] += to == "person"
            counts["missed_ai"] += right == "ai" and n not in in_ai
            counts["needless_ai"] += right != "ai" and n in in_ai
            out.append(
                {
                    "id": f"{doc}-p{n + 1}",
                    "doc": doc,
                    "page": n + 1,
                    "to": to,
                    "sent": n in in_ai,
                    "reason": result["reason"],
                    "measure": result["measure"],
                    "refused": refused.get(n),
                    "planted": marks.get(n),
                    "facts": facts,
                }
            )
    total = len(out)
    return counts | {
        "mode": mode,
        "pages": out,
        "total": total,
        "facts": counts["through"] + counts["missing"] + counts["wrong"],
        "price": PRICE,
        "at_million": round(counts["sent"] / total * MILLION * PRICE),
        "all_at_million": round(MILLION * PRICE),
    }
