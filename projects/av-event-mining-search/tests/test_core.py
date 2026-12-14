from avmine import evaluate
from avmine.corpus import QUERIES, build, gold
from avmine.search import Index, concept_tokens


def test_corpus_is_deterministic():
    a, b = build(), build()
    assert a == b and len(a) == 1500


def test_every_query_has_relevant_clips():
    clips = build()
    assert all(len(gold(attrs, clips)) >= 3 for _, attrs in QUERIES)


def test_paraphrases_share_concepts():
    assert "cyclist" in concept_tokens("person on a bike")
    assert "highway" in concept_tokens("on the interstate")


def test_rank_orders_by_score_and_filters_weather():
    idx = Index(build())
    hits = idx.rank("cyclist cut-in after dark", "vector", 10)
    scores = [s for _, s in hits]
    assert scores == sorted(scores, reverse=True)
    rain = idx.rank("pedestrian crossing", "hybrid", 10, weather="rain")
    assert rain and all(idx.clips[i].attrs["weather"] == "rain" for i, _ in rain)


def test_eval_gates_pass_and_mean_ordering():
    r = evaluate.run()
    assert r["passed"], r["gates"]
    assert r["mean_recall"]["hybrid"] > r["mean_recall"]["bm25"]
