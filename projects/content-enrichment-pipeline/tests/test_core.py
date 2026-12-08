import pytest

from contentops import enrich, evaluate, llm, publish, schema
from contentops.data import SEED
from contentops.lake import Lake, LakeError


def lake():
    lk = Lake()
    for i, d in SEED.items():
        lk.create(i, d, strict=False)
    return lk


def test_schema_rejects_bad_documents():
    assert "title: required" in schema.validate({"body": "x" * 50, "category": "how-to", "slug": "a"})
    errs = schema.validate({"title": "t", "slug": "Bad Slug", "category": "nope", "body": "short", "tags": ["x"]})
    assert len(errs) == 4 and any("vocabulary" in e for e in errs)
    extra = {"title": "t", "slug": "ok", "category": "how-to", "body": "b" * 50, "extra": 1}
    assert schema.validate(extra) == ["extra: not in the schema"]


def test_rule_tags_and_seo_title():
    assert enrich.rule_tags("Taped seams and a membrane keep rain out")[0] == "waterproof"
    assert enrich.rule_tags("What the crew thought") == []
    assert len(enrich.seo_title("x " * 60)) <= 60 and enrich.seo_title("short") == "short"


def test_pipeline_enriches_and_loop_guard():
    lk = lake()
    ev = lk.save("reproof-guide")
    tr = enrich.run(lk, ev, use_model=False)
    d = lk.get("reproof-guide")
    assert d.draft["tags"] and d.draft["summary"] and d.draft["seoTitle"]
    assert d.provenance["tags"]["source"] == "rule" and d.provenance["summary"]["source"] == "extract"
    assert enrich.run(lk, tr["write"])["skipped"].startswith("event came from the pipeline")


def test_editor_fields_are_not_overwritten():
    lk = lake()
    lk.patch("reproof-guide", {"summary": "Mine.", "tags": ["repair"], "seoTitle": "Mine"}, "editor")
    tr = enrich.run(lk, lk.save("reproof-guide"))
    assert tr["skipped"].startswith("nothing to enrich") and lk.get("reproof-guide").draft["summary"] == "Mine."


def test_untaggable_draft_is_left_for_a_person():
    lk = lake()
    enrich.run(lk, lk.save("rucksack-note"), use_model=False)
    e = lk.get("rucksack-note")
    assert not e.draft.get("tags") and "tags" in schema.missing_for_publish(e.draft)
    assert any("tags" in r for r in publish.gate(e, "ed"))


def test_gate_blocks_claims_and_missing_approval():
    lk = lake()
    enrich.run(lk, lk.save("overclaim"), use_model=False)
    reasons = publish.gate(lk.get("overclaim"), "ed")
    assert any("lifetime" in r for r in reasons) and any("guarantee" in r for r in reasons)
    enrich.run(lk, lk.save("take-back"), use_model=False)
    assert publish.gate(lk.get("take-back"), "") == ["approval: an editor must approve"]
    assert publish.gate(lk.get("take-back"), "ed") == []


def test_channels_one_source():
    lk = lake()
    enrich.run(lk, lk.save("ridgeline-shell"), use_model=False)
    c = publish.channels(lk.get("ridgeline-shell").draft)
    assert c["web"]["slug"] == "/journal/meet-the-ridgeline" and len(c["web"]["paragraphs"]) == 2
    assert len(c["social"]["text"]) <= 240 and c["email"]["subject"].startswith("Meet")


def test_grounding_and_one_tag():
    assert llm.grounded("Weighs 480 g.", "480 g") and not llm.grounded("Weighs 90 g.", "480 g")
    assert llm.one_tag("Waterproof.") == "waterproof" and llm.one_tag("banana") is None


def test_lake_duplicate_and_unknown():
    lk = lake()
    with pytest.raises(LakeError):
        lk.create("take-back", SEED["take-back"])
    with pytest.raises(LakeError):
        lk.get("nope")


def test_eval_gate():
    out = evaluate.run()
    assert out["gate"] and out["metrics"]["tag_recall"] < 1.0


def test_prewarm_lines_match_what_the_pipeline_sends():
    from contentops import prewarm
    recs = prewarm.lines()
    assert len(recs) == len(SEED) + 1
    assert sum(r["max_tokens"] == 6 for r in recs) == 1 and all(r["temperature"] == 0 for r in recs)
