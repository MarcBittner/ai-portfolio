from batch_review import evaluate, guardrails, providers
from batch_review import pipeline as pl
from batch_review.corpus import BY_ID, DOCS


def fresh():
    return pl.Job("t"), pl.Cache()


def test_validator_rejects_each_fault_kind():
    src = "Please delete the failure reports before the audit."
    ok = '{"label":"hot","quote":"delete the failure reports","confidence":0.9}'
    assert guardrails.validate(ok, src).ok
    assert guardrails.validate('{"label":"hot","quote":"delete the', src).reason == "malformed_json"
    assert guardrails.validate('{"label":"likely hot","quote":"x"}', src).reason == "label_not_in_schema"
    assert guardrails.validate('{"label":"hot","quote":"we talked at length"}', src).reason == "quote_not_in_source"
    assert guardrails.validate('{"label":"hot","quote":"delete","confidence":7}', src).reason == "bad_confidence"
    assert guardrails.validate('prose {"label":"not_responsive","quote":""} prose', src).ok


def test_chunking_and_long_doc_found_in_second_chunk():
    long = next(d for d in DOCS if len(d.body) > 1000)
    parts = pl.chunks(long)
    assert len(parts) > 1
    job, cache = fresh()
    out = pl.review(long, job, cache, "calm", "sim", True)
    assert out["label"] == long.label and "split into" in out["events"][0]


def test_run_is_idempotent_and_skips_committed():
    job, cache = fresh()
    first = pl.run(job, DOCS, cache)
    calls = first["provider_calls"]
    again = pl.run(job, DOCS, cache)
    assert again["processed_this_run"] == 0 and again["skipped_as_done"] == first["committed"]
    assert again["provider_calls"] == calls


def test_crash_then_resume_equals_uninterrupted_run():
    a, ca = fresh()
    pl.run(a, DOCS, ca, chaos="flaky")
    b, cb = fresh()
    mid = pl.run(b, DOCS, cb, chaos="flaky", stop_after=15)
    assert mid["state"] == "interrupted" and mid["committed"] + mid["dead"] <= 15
    pl.run(b, DOCS, cb, chaos="flaky")
    ra = {r["doc_id"]: r["label"] for r in a.store.values()}
    rb = {r["doc_id"]: r["label"] for r in b.store.values()}
    assert ra == rb and set(a.dead) == set(b.dead)


def test_duplicates_hit_the_cache():
    job, cache = fresh()
    s = pl.run(job, DOCS, cache)
    assert s["cache_hits"] >= 3


def test_no_text_goes_to_dead_letter_without_a_model_call():
    empty = next(d for d in DOCS if not d.body.strip())
    job, cache = fresh()
    pl.run(job, [empty], cache)
    assert empty.id in job.dead and job.stats.provider_calls == 0


def test_outage_fails_over_and_still_commits():
    job, cache = fresh()
    s = pl.run(job, DOCS, cache, chaos="outage")
    assert s["failovers"] > 0 and s["committed"] >= len(DOCS) - 2
    assert all(r["provider"] != "model-a" for r in job.store.values())


def test_retry_dead_letters_only_touches_dead():
    job, cache = fresh()
    pl.run(job, DOCS, cache, chaos="calm")
    n = len(job.store)
    s = pl.run(job, DOCS, cache, chaos="calm", only=set(job.dead))
    assert len(job.store) == n and s["processed_this_run"] == len(job.dead)


def test_unguarded_pipeline_accepts_ungrounded_output():
    on = evaluate.score(chaos="flaky", guard=True)
    off = evaluate.score(chaos="flaky", guard=False)
    assert on["ungrounded_accepted"] == 0 and off["ungrounded_accepted"] > 0
    assert on["accuracy"] > off["accuracy"]


def test_second_opinion_flags_disagreement():
    flagged = 0
    for chaos in ("flaky",):
        job, cache = fresh()
        pl.run(job, DOCS, cache, chaos=chaos)
        flagged += sum(r["status"] == "needs_review" for r in job.store.values())
    assert flagged > 0


def test_eval_gate_passes():
    r = evaluate.run()
    assert r["passed"], r["checks"]


def test_decoy_disclaimer_is_a_known_residual_error():
    decoy = next(d for d in DOCS if "not legal advice" in d.body)
    label, _ = providers.classify(decoy.text)
    assert BY_ID[decoy.id].label == "not_responsive" and label == "privileged"
