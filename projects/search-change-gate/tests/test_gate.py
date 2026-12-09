import math

from searchgate import data, evaluate, gate
from searchgate.changes import CHANGES


def test_ndcg_and_mrr_by_hand():
    rels = {"a": 3, "b": 1}
    assert gate.ndcg(["a", "b"], rels) == 1.0
    assert math.isclose(gate.ndcg(["b", "a"], rels), (1 + 7 / math.log2(3)) / (7 + 1 / math.log2(3)))
    assert gate.reciprocal_rank(["b", "a"], rels) == 0.5


def test_data_is_reproducible_and_labelled():
    assert data.catalog() == data.catalog()
    assert all(q.rels for q in gate.QUERIES)


def test_guided_changes():
    verdicts = {k: gate.review(c["patch"])["verdict"] for k, c in CHANGES.items()}
    assert verdicts == {"synonyms": "SHIP", "semantic-first": "BLOCK",
                        "bigger-embeddings": "BLOCK", "relax-gate": "BLOCK"}


def test_average_up_but_a_class_broke_is_blocked():
    r = gate.review(CHANGES["semantic-first"]["patch"])
    assert r["overall"]["ndcg"]["after"] > r["overall"]["ndcg"]["before"]
    assert [c["name"] for c in r["checks"] if not c["ok"]] == ["part_number: no regression"]


def test_eval_passes_and_beats_average_only():
    result = evaluate.run()
    assert result["passed"]
    assert sum(r["average_only_correct"] for r in result["rows"]) < sum(
        r["gate_correct"] for r in result["rows"])
