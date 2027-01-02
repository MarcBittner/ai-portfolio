"""Writes the 72 labelled cuts. The answers were written with the talks, before any link or rule."""

import json
import pathlib

HERE = pathlib.Path(__file__).parent
rows = []
for line in (HERE / "cuts.txt").read_text().splitlines():
    talk, start, end, fair, way, why = line.split("|")
    rows.append({"talk": talk, "start": int(start), "end": int(end), "fair": fair == "yes",
                 "way": None if way == "-" else way, "why": why})
body = ",\n".join(json.dumps(r) for r in rows)
(HERE.parent / "src" / "clipcheck" / "data" / "cuts.json").write_text(f"[\n{body}\n]\n")
print(len(rows), sum(r["fair"] for r in rows), sum(not r["fair"] for r in rows))
