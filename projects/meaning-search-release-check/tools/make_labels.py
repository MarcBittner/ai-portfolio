"""Labels as a shop gets them: only what an older version showed, and not always right.

The older version matched keywords in product names only and had smaller meaning vectors
learned without past searches. The first ten of each of its two lists were labelled.
Run: python tools/make_labels.py
"""

import json
import random
from pathlib import Path

import numpy as np
from train import learn, tokens

from meaningcheck.engine import DATA, Shop, best
from meaningcheck.keyword import Field
from meaningcheck.text import words

TRUTH = Path(__file__).resolve().parents[1] / "tests" / "truth"
STEPS = ["irrelevant", "complement", "substitute", "exact"]


def right_label(need, product):
    if product["kind"] in need["kinds"]:
        return "exact" if set(need["props"]) <= set(product["props"]) else "substitute"
    return "complement" if product["kind"] in need["goes_with"] else "irrelevant"


def older_lists(shop):
    names = Field({pid: words(p["name"]) for pid, p in shop.products.items()})
    vocab, docs = learn([f"{p['name']} {p['text']}" for p in shop.products.values()], 40)
    ids = list(shop.products)
    for s in shop.searches:
        keyword = {}
        for w in words(s["query"]):
            for pid, score in names.score(w, 1.2, 0.75).items():
                keyword[pid] = keyword.get(pid, 0) + score
        vec = sum((vocab[w] for w in tokens(s["query"]) if w in vocab), np.zeros(40))
        size = np.linalg.norm(vec)
        meaning = dict(zip(ids, (docs @ vec / size).tolist(), strict=True)) if size else {}
        yield s["id"], list(best(keyword, 10)), list(best(meaning, 10))


def main():
    shop = Shop.load()
    needs = {n["id"]: n for n in json.loads((TRUTH / "needs.json").read_text())}
    truth = json.loads((TRUTH / "products.json").read_text())
    rng = random.Random(2026)
    out = {}
    wrong = total = 0
    for qid, keyword, meaning in older_lists(shop):
        row = {}
        for pid in sorted(set(keyword + meaning)):
            label = right_label(needs[qid], truth[pid])
            total += 1
            if rng.random() < 0.05:
                i = STEPS.index(label)
                label = STEPS[rng.choice([j for j in (i - 1, i + 1) if 0 <= j < 4])]
                wrong += 1
            row[pid] = label
        out[qid] = row
    (DATA / "labels.json").write_text(json.dumps(out, separators=(",", ":")) + "\n")
    print(total, "labels,", wrong, "off by one step")


if __name__ == "__main__":
    main()
