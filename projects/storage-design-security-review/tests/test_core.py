from storage_review.data import SAMPLES
from storage_review.evaluate import run
from storage_review.review import review
from storage_review.suggest import parse

DOCS = {s["id"]: s["doc"] for s in SAMPLES}


def test_samples_tell_the_walkthrough_story():
    relay = review(DOCS["upload-relay"])
    assert relay["verdict"] == "REDESIGN BEFORE CODING"
    assert {"READ-VERIFY", "WRITE-AUTH", "ACK-QUORUM", "CACHE-KEY"} <= set(relay["flaws"])
    write = review(DOCS["certified-write"])
    assert write["verdict"] == "BUILD WITH CONDITIONS" and write["flaws"] == ["CACHE-KEY"]
    assert {"CONFIDENTIAL", "DELETE-AUTH", "REPLAY"} <= set(review(DOCS["private-share"])["flaws"])


def test_every_finding_cites_a_sentence_from_the_doc():
    for doc in DOCS.values():
        r = review(doc)
        for f in r["findings"]:
            assert f["cite"] and all(c in r["sentences"] for c in f["cite"]), f["id"]


def test_negated_or_deferred_control_does_not_count():
    assert "READ-VERIFY" in review("Readers fetch blobs. They do not verify the hash.")["flaws"]
    assert "READ-VERIFY" in review("Readers fetch blobs. Verifying the hash is planned.")["flaws"]
    assert "READ-VERIFY" not in review("Readers fetch blobs and verify the hash.")["flaws"]


def test_unrelated_text_is_not_reviewed():
    assert review("Lunch is at noon.")["verdict"] == "NOT ENOUGH TO REVIEW"


def test_model_lines_need_a_real_citation():
    kept, dropped = parse("2 | A node could withhold slivers at read time.\n99 | Out of range line number here.\nSure, here you go!", 5)
    assert [n for n, _ in kept] == [2] and dropped == 2


def test_eval_gate_and_held_out_reported():
    r = run()
    assert r["gate_passed"] and r["core"]["wrong"] == []
    assert r["held_out"]["cases"] == 7
