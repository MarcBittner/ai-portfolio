"""The count over the made-up call pairs, and the release check.

python -m callprep.evalrun           print the counts of both sets
python -m callprep.evalrun --check   fail if a change lets one more unsupported promise through, or loses one
"""

import json
import sys

from callprep import corpus, pipeline

BASELINE = corpus.DATA / "eval" / "baseline.json"


def score(pair):
    result = pipeline.read_calls(pair["client"], pair["first_name"], pair["calls"])
    gold = {i["id"]: i for i in pair["items"]}

    def match(entry):
        turns = {p["turn_no"] for p in entry["proofs"] if p["role"] == "client"} or {p["turn_no"] for p in entry["proofs"]}
        return next((i for i in pair["items"] if i["call"] == entry["call"] and turns & set(i["turns"])), None)

    out = {"unsupported": [], "found": set(), "asked": set(), "wrong_change": []}
    for record in result["promises"]:
        for entry in record["history"]:
            item = match(entry)
            if not item or not item["promise"]:
                spot = f"{pair['pair']}:{entry['call']}:{entry['proofs'][-1]['turn_no']}"
                out["unsupported"].append((item["id"] if item else spot, item["why"] if item else "not_listed"))
                continue
            out["found"].add(item["id"])
            if item["change"] != entry["change"]:
                out["wrong_change"].append((item["id"], item["change"], entry["change"]))
    for entry in result["ask_her"]:
        item = match(entry)
        if item and item["promise"]:
            out["asked"].add(item["id"])
    out["missed"] = sorted(i for i, g in gold.items() if g["promise"] and i not in out["found"])
    out["left_out"] = len(result["left_out"])
    out["left_out_quote_stands"] = sum(x["quote_stands"] for x in result["left_out"])
    return out


def run(name):
    pairs = corpus.pairs(name)
    scores = [score(p) for p in pairs]
    items = [i for p in pairs for i in p["items"]]
    unsupported = [u for s in scores for u in s["unsupported"]]
    wrong = [w for s in scores for w in s["wrong_change"]]
    kinds = {}
    for item in items:
        if not item["promise"]:
            kinds.setdefault(item["why"], {"of": 0, "shown": 0})["of"] += 1
    for _, why in unsupported:
        kinds.setdefault(why, {"of": 0, "shown": 0})["shown"] += 1
    return {
        "pairs": len(pairs),
        "things": len(items),
        "real": sum(i["promise"] for i in items),
        "not_promised": sum(not i["promise"] for i in items),
        "unsupported_shown": sorted(u for u, _ in unsupported),
        "missed": sorted(m for s in scores for m in s["missed"]),
        "asked_instead": sorted(a for s in scores for a in s["asked"] - s["found"]),
        "wrong_change": sorted(wrong),
        "left_out": sum(s["left_out"] for s in scores),
        "left_out_quote_stands": sum(s["left_out_quote_stands"] for s in scores),
        "kinds": dict(sorted(kinds.items())),
    }


def regressions():
    baseline = json.loads(BASELINE.read_text())
    found = []
    for name, known in baseline.items():
        now = run(name)
        for label in ("unsupported_shown", "missed"):
            found += [f"{name}: new in {label}: {x}" for x in now[label] if x not in known[label]]
    return found


def main(argv):
    if "--check" in argv:
        found = regressions()
        print("\n".join(found) or "no regression")
        return 1 if found else 0
    results = {name: run(name) for name in ("build", "aside") if name in argv or not argv or "--save" in argv}
    print(json.dumps(results, indent=1))
    if "--save" in argv:
        keep = {n: {k: r[k] for k in ("unsupported_shown", "missed")} for n, r in results.items()}
        BASELINE.write_text(json.dumps(keep, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
