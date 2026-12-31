"""Turns scripts.txt (text and answer key) into app/data/scripts.json. The order is fixed by a seed."""
import json
import random
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
rows = []
for line in (ROOT / "scripts/scripts.txt").read_text().splitlines():
    verdict, rules, text = line.split("|", 2)
    bad = re.search("«(.+?)»", text)
    rows.append({
        "text": text.replace("«", "").replace("»", ""),
        "label": {"verdict": verdict, "rules": [] if rules == "-" else rules.split(","),
                  "sentence": bad.group(1) if bad else None},
    })
random.Random(60).shuffle(rows)
rows = [{"n": i, **r} for i, r in enumerate(rows, 1)]
(ROOT / "app/data").mkdir(exist_ok=True)
(ROOT / "app/data/scripts.json").write_text(json.dumps(rows, indent=1, ensure_ascii=False) + "\n")
print(len(rows), sum(r["label"]["verdict"] == "pass" for r in rows), "pass")
