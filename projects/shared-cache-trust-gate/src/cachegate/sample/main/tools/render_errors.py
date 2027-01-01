import html
from pathlib import Path

rows = []
for line in Path("docs/errors.txt").read_text().splitlines():
    code, _, text = line.partition(" ")
    rows.append(f"<tr><td>{code}</td><td>{html.escape(text)}</td></tr>")
Path("out/errors.html").write_text("<table>\n" + "\n".join(rows) + "\n</table>\n")
