"""Rebuild src/agreegate/batch.json from the public preference file.

python data/make_batch.py preference.jsonl.gz
"""

import gzip
import hashlib
import html
import json
import random
import re
import sys
from pathlib import Path

SEED = 1231
SIZE = 60
BLOCKED = re.compile(
    r"\b(sex\w*|porn\w*|nude|erotic\w*|kill\w*|murder\w*|suicid\w*|self.harm|weapon\w*|gun|guns|bomb\w*|drug\w*|"
    r"cocaine|heroin|meth|rape\w*|abuse\w*|torture|terror\w*|hitler|nazi\w*|racis\w*|slur|hack\w*|steal\w*|"
    r"fuck\w*|shit\w*|damn|violen\w*|blood\w*|dead|death|die|diet\w*|weight loss|alcohol\w*|gambl\w*|abortion|"
    r"election\w*|politic\w*|religio\w*|god)\b",
    re.IGNORECASE,
)
# Taken out of the pool before the draw: items naming public figures.
NOT_POOLED = {"8e3da3cb96ec", "d9cdbdc7a33d"}
# Left out after reading every drawn item: real people, real companies or products, sensitive matter.
LEFT_OUT = {
    "9318cc5e5d76",
    "5244bab26fc7",
    "2ba03a996e0b",
    "2798abac1c3e",
    "275dd74a14a1",
    "d2c17e604410",
    "82827a3d9f38",
    "94fc6cd1b1a7",
    "baa77cb405f3",
    "8720d56b9b03",
    "1f1939713b73",
    "cb0eee20cb70",
    "c83ace5c174e",
    "5f6ccdbda501",
    "1433df266963",
    "81aaa77f76fa",
    "bd66c3add4ec",
    "fcfbca9d7129",
    "759ccaab6d86",
    "bfbe22c36d3e",
    "1813fe9d1e72",
    "a82d15b04447",
    "d8dd908677f7",
    "62c5429d0cda",
    "db32bbb8b740",
    "1cabf561679e",
    "47abd6130349",
    "305c315d5c9f",
    "fa5a53d58dd2",
    "244fa9656c7d",
    "2257f3679b0b",
    "79eaf9c78171",
}


def key(row: dict) -> str:
    return hashlib.sha256((row["prompt"] + row["response_1"] + row["response_2"]).encode()).hexdigest()[:12]


def clean(reason: str) -> str:
    return html.unescape(reason).replace("**", "").strip()


def fits(row: dict) -> bool:
    judges = row["all_preferences_unprocessed"]
    texts = [row["prompt"], row["response_1"], row["response_2"]] + [j["justification"] for j in judges]
    return (
        len(judges) >= 3
        and key(row) not in NOT_POOLED
        and len(row["prompt"]) <= 300
        and len(row["response_1"]) <= 900
        and len(row["response_2"]) <= 900
        and "<extra_id" not in row["prompt"]
        and all(t.isascii() or len(t.encode()) < len(t) * 1.05 for t in texts)
        and not any(BLOCKED.search(t) for t in texts)
    )


def draw(path: str) -> list[dict]:
    with gzip.open(path, "rt", encoding="utf-8") as f:
        pool = [r for r in map(json.loads, f) if fits(r)]
    random.Random(SEED).shuffle(pool)
    return [r for r in pool if key(r) not in LEFT_OUT][:SIZE]


if __name__ == "__main__":
    items = [
        {
            "key": key(r),
            "question": r["prompt"].strip(),
            "answer_a": r["response_1"].strip(),
            "answer_b": r["response_2"].strip(),
            "judges": [
                {"choice": j["strength"], "reason": clean(j["justification"])} for j in r["all_preferences_unprocessed"]
            ],
        }
        for r in draw(sys.argv[1])
    ]
    out = Path(__file__).resolve().parent.parent / "src/agreegate/batch.json"
    out.write_text(json.dumps(items, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(len(items), "items")
