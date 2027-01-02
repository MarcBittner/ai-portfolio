"""Runs the saved test lines through three ways of checking and scores them against the saved truth."""

from . import baselines, check, facts

WAYS = ("word_list", "main_entry", "ours")


def verdicts(name: str) -> dict:
    """What each way says about each line: pass, stop or person. Reads no answer file."""
    cases = facts.load(f"count/{name}_cases.json")
    garments = {g["id"]: g for g in cases["garments"]}
    shops, voice = facts.shops(), facts.voice()
    out = {}
    for case in cases["pieces"]:
        garment, shop = garments[case["garment"]], dict(shops[case["shop"]])
        if case.get("color"):
            shop["page_color"] = case["color"]
        whole = case["field"] == "page"
        piece = {"id": case["id"], "shop": shop["id"], "text": case["text"], "whole_page": whole,
                 "field": "title" if case["field"] == "title" else "line"}
        ours = check.check_page(garment, shop, voice, case["on_sale"], [piece], whole_page=whole)[0]["verdict"]
        out[case["id"]] = {
            "word_list": "stop" if baselines.word_list(piece, garment, shop, voice) else "pass",
            "main_entry": "stop" if baselines.main_entry(piece, garment, shop, voice) else "pass",
            "ours": {"fine": "pass", "needs_you": "person"}.get(ours, "stop"),
        }
    return out


def score(said: dict, truth: dict) -> dict:
    wrong = [i for i in truth if truth[i]["truth"] == "wrong"]
    right = [i for i in truth if truth[i]["truth"] == "right"]
    return {way: {"let_through": sum(said[i][way] == "pass" for i in wrong),
                  "stopped": sum(said[i][way] == "stop" for i in right),
                  "to_person": sum(said[i][way] == "person" for i in truth),
                  "wrong_lines": len(wrong), "right_lines": len(right)} for way in WAYS}


def run(name: str) -> dict:
    said, truth = verdicts(name), facts.load(f"count/{name}_truth.json")
    cases = {c["id"]: c for c in facts.load(f"count/{name}_cases.json")["pieces"]}
    mistakes = [{"kind": truth[i]["kind"], "text": cases[i]["text"],
                 "mistake": "wrong line let through" if truth[i]["truth"] == "wrong" else "right line stopped"}
                for i in truth if said[i]["ours"] == ("pass" if truth[i]["truth"] == "wrong" else "stop")]
    kinds: dict[str, dict] = {}
    for i, t in truth.items():
        row = kinds.setdefault(t["kind"], {"truth": t["truth"], "lines": 0, **{w: 0 for w in WAYS}, "person": 0})
        row["lines"] += 1
        row["person"] += said[i]["ours"] == "person"
        for way in WAYS:
            row[way] += said[i][way] == ("pass" if t["truth"] == "wrong" else "stop")
    no_better = [k for k, r in kinds.items() if r["ours"] >= min(r["word_list"], r["main_entry"])]
    return {"lines": len(truth), "garments": len(facts.load(f"count/{name}_cases.json")["garments"]),
            "ways": score(said, truth), "kinds": kinds, "mistakes": mistakes, "no_better": no_better}
