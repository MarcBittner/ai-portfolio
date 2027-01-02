"""Lays the checker's answers beside those of the second program: python tools/exam.py exam.json[.gz]"""
import collections
import gzip
import json
import sys

from doorcheck import rules


def compare(companies):
    faults = collections.Counter(closed_but_open=0, fine_but_stopped=0, unknown_but_knowable=0, other=0)
    examples, total = [], 0
    for number, company in enumerate(companies):
        exports = company["exports"]
        for choice in rules.CHOICES:
            mine = rules.run(exports, choice)["accounts"]
            for upn, theirs in company["answers"].items():
                got = (mine[upn]["stranger"], mine[upn]["user"])
                for question, a, b in zip(("stranger", "user"), got, theirs[choice], strict=True):
                    total += 1
                    if a == b:
                        continue
                    if question == "stranger" and a == "no" and b == "yes":
                        kind = "closed_but_open"
                    elif question == "user" and a == "yes" and b == "no":
                        kind = "fine_but_stopped"
                    elif a == "unknown":
                        kind = "unknown_but_knowable"
                    else:
                        kind = "other"
                    faults[kind] += 1
                    examples.append((kind, number, choice, upn, question, a, b))
    return total, faults, examples


if __name__ == "__main__":
    opener = gzip.open if sys.argv[1].endswith(".gz") else open
    with opener(sys.argv[1], "rt") as handle:
        total, faults, examples = compare(json.load(handle))
    print(total, "answers;", dict(faults))
    seen = collections.Counter()
    for e in examples:
        key = (e[0], e[4], e[5], e[6])
        seen[key] += 1
        if seen[key] <= 3:
            print(*e)
    print({" ".join(k): v for k, v in seen.items()})
