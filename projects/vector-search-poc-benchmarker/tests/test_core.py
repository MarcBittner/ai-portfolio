import numpy as np
import pytest

from vsbench import corpus, health
from vsbench.bench import benchmark
from vsbench.chunking import chunk_prospect
from vsbench.index import IVF, SQ8, Flat


def test_corpus_is_deterministic():
    a, b = corpus.build("helpdesk-kb"), corpus.build("helpdesk-kb")
    assert [d.text for d in a.docs] == [d.text for d in b.docs]
    assert len(a.docs) == 240 and len(a.queries) == 40
    assert all(q.gold in {d.id for d in a.docs} for q in a.queries)


def test_chunking_overlaps_and_covers():
    p = corpus.build("contract-clauses")
    chunks = chunk_prospect(p, 40)
    doc = p.docs[0]
    mine = [c for c in chunks if c.doc == doc.id]
    assert len(mine) > 3
    assert mine[0].text.split()[0] == doc.text.split()[0]
    assert mine[-1].text.split()[-1] == doc.text.split()[-1]
    assert mine[1].text.split()[0] == doc.text.split()[30]


@pytest.fixture
def toy():
    vecs = np.array([[1, 0], [0.9, 0.1], [0, 1], [0.1, 0.9], [-1, 0]], dtype=np.float32)
    vecs /= np.linalg.norm(vecs, axis=1, keepdims=True)
    meta = np.array(["a", "b", "a", "b", "a"])
    return vecs, meta


def test_flat_pre_filter_returns_only_matching(toy):
    vecs, meta = toy
    ids, scanned = Flat(vecs, meta).search(np.array([1, 0], np.float32), 3, "b", "pre")
    assert ids == [1, 3] and scanned == 2


def test_flat_post_filter_can_return_fewer_than_k(toy):
    vecs, meta = toy
    ids, scanned = Flat(vecs, meta).search(np.array([1, 0], np.float32), 2, "b", "post", overfetch=1)
    assert ids == [1] and scanned == 5


def test_sq8_close_to_exact(toy):
    vecs, meta = toy
    q = np.array([1, 0], np.float32)
    assert SQ8(vecs, meta).search(q, 2)[0] == Flat(vecs, meta).search(q, 2)[0]


def test_ivf_probing_all_lists_is_exact():
    rng = np.random.default_rng(1)
    vecs = rng.normal(size=(60, 8)).astype(np.float32)
    vecs /= np.linalg.norm(vecs, axis=1, keepdims=True)
    meta = np.array(["x"] * 60)
    q = vecs[3]
    assert IVF(vecs, meta, 1.0).search(q, 5)[0] == Flat(vecs, meta).search(q, 5)[0]
    ivf = IVF(vecs, meta, 0.25)
    assert ivf.search(q, 5)[1] < 60


def test_injected_defects_are_diagnosed_exactly():
    base = corpus.build("helpdesk-kb")
    assert health.diagnose(base) == []
    for defect in corpus.DEFECTS[1:]:
        found = [f["code"] for f in health.diagnose(corpus.inject(base, defect))]
        assert found == [defect]


def test_drift_evidence_names_the_spellings():
    f = health.diagnose(corpus.sample("retail-catalog"))[0]
    assert f["code"] == "metadata_drift"
    assert "emea" in f["evidence"]["spellings"]["EMEA"]
    assert f["evidence"]["row_count"] > 40


@pytest.mark.parametrize("defect", corpus.DEFECTS[1:])
def test_fix_clears_the_finding(defect):
    p = corpus.inject(corpus.build("contract-clauses"), defect)
    assert health.diagnose(health.apply_fix(p, defect)) == []


def test_baseline_recall_is_one_and_post_filter_loses_recall():
    rows = {r["id"]: r for r in benchmark(corpus.build("helpdesk-kb"))["designs"]}
    assert rows["c80-flat-pre"]["ann_recall"] == 1.0
    assert rows["c80-flat-post"]["ann_recall"] < 1.0
    assert rows["c80-sq8-pre"]["monthly_usd"] < rows["c80-flat-pre"]["monthly_usd"] / 3
    assert rows["c40-flat-pre"]["vectors"] > rows["c160-flat-pre"]["vectors"] * 3


def test_drift_collapses_filtered_hit_rate():
    clean = benchmark(corpus.build("retail-catalog"))["designs"]
    drift = benchmark(corpus.sample("retail-catalog"))["designs"]
    c = next(r for r in clean if r["id"] == "c80-flat-pre")["hit5"]
    d = next(r for r in drift if r["id"] == "c80-flat-pre")["hit5"]
    assert c - d > 0.3
