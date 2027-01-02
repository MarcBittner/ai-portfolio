"""Every draft whose decision differs from the right answer was looked at by hand."""

from conftest import load


def norm(rows):
    return sorted((r["order"], r["action"], float(r.get("amount") or 0)) for r in rows if r["action"] != "refuse")


def test_every_difference_has_a_verdict(pages):
    verdicts = load("verdicts.json")
    known = set(verdicts["wrong"]) | set(verdicts["accepted"])
    for messages, drafts in (("messages.json", "drafts.json"), ("heldout.json", "heldout_drafts.json")):
        recorded = {**load(drafts), **(load("planted.json") if messages == "messages.json" else {})}
        for m in load(messages):
            draft = recorded[m["id"]]
            shops = {p["shop"] for p in draft["pages"]}
            if norm(m["answer"]) != norm(draft["decisions"]) or shops - {m["shop"]}:
                assert m["id"] in known, m["id"]
