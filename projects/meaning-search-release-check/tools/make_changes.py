"""The 40 made-up ranking changes, written down before the check existed.

The last ten are kept aside and counted apart. Run: python tools/make_changes.py
"""

import json
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "src" / "meaningcheck" / "data" / "changes.json"
MILK = {"milk": ["drink"]}
NEAR = {"fizzy": ["sparkling"], "pop": ["cola"], "loaf": ["bread"], "tin": ["can"]}
FREE = {"decaffeinated": ["decaf"], "without": ["free"]}
FILLER = ["a", "for", "the", "to", "something", "of"]

CHANGES = [
    ("Meaning counts 20 percent", {"meaning": 20}),
    ("Meaning counts 50 percent", {"meaning": 50}),
    ("Meaning counts 80 percent", {"meaning": 80}),
    ("Meaning only", {"meaning": 100}),
    ("Product name counts once more", {"name_boost": 1}),
    ("Product name counts three times more", {"name_boost": 3}),
    ("Synonyms: fizzy, pop, loaf, tin", {"synonyms": NEAR}),
    ("Synonym: milk also finds drink", {"synonyms": MILK}),
    ("Synonyms: decaffeinated, without", {"synonyms": FREE}),
    ("Stop words: a, for, the, to, something, of", {"stopwords": FILLER}),
    ("Stop words also drop free, no, without", {"stopwords": FILLER + ["free", "no", "without"]}),
    ("Plurals no longer cut off", {"stem": False}),
    ("Repeated words count more (k1 2.0)", {"k1": 2.0}),
    ("Repeated words count less (k1 0.4)", {"k1": 0.4}),
    ("Long texts are not held back (b 0)", {"b": 0.0}),
    ("Long texts are held back fully (b 1)", {"b": 1.0}),
    ("k1 1.21 instead of 1.2", {"k1": 1.21}),
    ("b 0.74 instead of 0.75", {"b": 0.74}),
    ("Stop word nobody types: whom", {"stopwords": ["whom"]}),
    ("Synonym nobody types: courgette", {"synonyms": {"courgette": ["zucchini"]}}),
    ("Meaning 10 percent, name once more", {"meaning": 10, "name_boost": 1}),
    ("Meaning 40 percent with stop words", {"meaning": 40, "stopwords": FILLER}),
    ("Meaning 30 percent, name twice more", {"meaning": 30, "name_boost": 2}),
    ("Name once more and k1 0.9", {"name_boost": 1, "k1": 0.9}),
    ("b 0.4 instead of 0.75", {"b": 0.4}),
    ("Meaning 60 percent with synonyms", {"meaning": 60, "synonyms": NEAR}),
    ("Plurals kept and meaning 30 percent", {"stem": False, "meaning": 30}),
    ("Stop word: with", {"stopwords": ["with"]}),
    ("Synonym: snack also finds bar", {"synonyms": {"snack": ["bar"]}}),
    ("k1 1.0 instead of 1.2", {"k1": 1.0}),
    # Kept aside.
    ("Meaning counts 10 percent", {"meaning": 10}),
    ("Meaning counts 30 percent", {"meaning": 30}),
    ("Meaning counts 70 percent", {"meaning": 70}),
    ("Product name counts twice more", {"name_boost": 2}),
    ("Synonym: spread also finds butter", {"synonyms": {"spread": ["butter"]}}),
    ("Stop words: and, in, on", {"stopwords": ["and", "in", "on"]}),
    ("k1 1.5 and b 0.6", {"k1": 1.5, "b": 0.6}),
    ("b 0.76 instead of 0.75", {"b": 0.76}),
    ("Meaning 50 percent, name three times more", {"meaning": 50, "name_boost": 3}),
    ("Stop words with free, meaning 30 percent", {"stopwords": ["free"], "meaning": 30}),
]

if __name__ == "__main__":
    rows = [{"n": i + 1, "title": t, "aside": i >= 30, "config": c} for i, (t, c) in enumerate(CHANGES)]
    OUT.write_text(json.dumps(rows, separators=(",", ":")) + "\n")
    print(len(rows))
