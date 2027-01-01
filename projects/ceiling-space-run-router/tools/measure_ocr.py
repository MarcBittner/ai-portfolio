"""Measures how many size fields of made-up test drawings the reader gets right.

    dotnet build src/Web -c Release && python3 tools/measure_ocr.py 60
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

root = Path(__file__).resolve().parent.parent
app = root / "src/Web/bin/Release/net8.0/Web.dll"
count = int(sys.argv[1]) if len(sys.argv) > 1 else 60

with tempfile.TemporaryDirectory() as out:
    subprocess.run([sys.executable, str(root / "tools/make_drawings.py"), "--test", str(count), out], check=True)
    images = sorted(str(p) for p in Path(out).glob("*.png"))
    result = subprocess.run(["dotnet", str(app), "read", *images], check=True, capture_output=True, text=True)
    tally = {kind: {"drawings": 0, "fields": 0, "right": 0, "heldForAPerson": 0, "wrongButAccepted": 0} for kind in ("clean", "smudged")}
    for line in result.stdout.splitlines():
        got = json.loads(line)
        truth = json.loads((Path(out) / got["file"]).with_suffix(".json").read_text())
        t = tally["smudged" if truth["poor"] else "clean"]
        t["drawings"] += 1
        for row, want in zip(got["rows"], truth["rows"]):
            columns = {"width": 2, "height": 3, "diameter": 4}
            for field in row["Fields"]:
                t["fields"] += 1
                if field["Value"] is None:
                    t["heldForAPerson"] += 1
                elif str(field["Value"]) == want[columns[field["Name"]]]:
                    t["right"] += 1
                else:
                    t["wrongButAccepted"] += 1
    print(json.dumps(tally, indent=2))
