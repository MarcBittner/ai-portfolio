"""Offline eval with the pattern extractor: field accuracy and decision accuracy per labelled note. `python -m tsas.evaluate`."""
import sys
from functools import cache

from tsas import domain
from tsas.extract import extract
from tsas.screen import screen


@cache
def report() -> dict:
    rows = []
    for nid, n in domain.NOTES.items():
        got = extract(n["text"], use_ai=False)
        ok = sum(1 for f in domain.FIELDS if (got["fields"].get(f) or {}).get("value") == n["truth"][f])
        decision = screen(got["fields"])["decision"]
        rows.append({"note": nid, "fields_correct": f"{ok}/{len(domain.FIELDS)}", "ungrounded_dropped": len(got["dropped"]),
                     "expected": n["expect"], "decision": decision, "match": decision == n["expect"]})
    ok = all(r["match"] for r in rows)
    return {"rows": rows, "gate": "pass" if ok else "fail"}


def main() -> int:
    r = report()
    for row in r["rows"]:
        print(row)
    print("regression gate:", r["gate"])
    return 0 if r["gate"] == "pass" else 1


if __name__ == "__main__":
    sys.exit(main())
