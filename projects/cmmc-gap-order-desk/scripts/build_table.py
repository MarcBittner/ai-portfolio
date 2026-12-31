"""Writes src/cmmcorder/data/requirements.json from the text of Annex A of the DoD Assessment Methodology 1.2.1."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).parents[1]
FIRST = re.compile(r"^(3\.\d+\.\d+)\*?\s+(.*?)\s{2,}(3 to 5|5|3|1|NA)(?:\s|$)")


def rows(text):
    out, cur = [], None
    for line in text.replace("\f", "").splitlines():
        m = FIRST.match(line)
        if m:
            cur = {"id": m[1], "points": m[3], "text": m[2], "col": line.index(m[3], m.end(2))}
            out.append(cur)
        elif cur and re.match(r"^ {4,10}[^ 0-9*]", line):
            part = re.split(r"\s{3,}", line[: cur["col"] - 1].strip())[0]
            cur["text"] += " " + part
    for r in out:
        del r["col"]
        r["text"] = re.sub(r"(?<=\w)- (?=\w)", "-", re.sub(r"\s+", " ", r["text"]).strip()).rstrip(".") + "."
    return out


if __name__ == "__main__":
    data = rows((ROOT / "tests/sources/dod_methodology_annex_a.txt").read_text())
    (ROOT / "src/cmmcorder/data/requirements.json").write_text(json.dumps(data, indent=0) + "\n")
    print(len(data))
