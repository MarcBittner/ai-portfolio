"""Against the real published file (85 MB, downloaded once). Numbers here are the ones the docs state."""
import random
from pathlib import Path

import pytest

from leeway import adapter, build, criteria, cut, engine

pytestmark = pytest.mark.integration


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    out = tmp_path_factory.mktemp("real")
    raw = build.ROOT / "raw"
    cfg, crit_dir = build.paths(build.ROOT / "adapters" / "dmhc.yaml")
    build.build(build.ROOT / "adapters" / "dmhc.yaml", raw if Path(raw / "imr.csv").exists() else out / "raw", out)
    return out / "dmhc", cfg, crit_dir


def test_verdicts_match_what_is_published(built):
    import json

    out, _, _ = built
    m = json.loads((out / "map.json").read_text())
    by = {t["type"]: t for t in m["types"]}
    assert m["later_cases"] == 3268 and m["ingest"]["rows_read"] == 42749
    assert [t["type"] for t in m["types"] if t["verdict"] == "run_alone"] == []
    assert [t["type"] for t in m["types"] if t["verdict"] == "no_ai"] == ["Pain Management / Viscosupp Injection"]
    visc, weight = by["Pain Management / Viscosupp Injection"], by["Pharmacy / Weight Control"]
    assert (visc["right"], visc["covered"], round(visc["floor"], 3)) == (94, 95, 0.943)
    assert (weight["right"], weight["covered"], round(weight["floor"], 3), weight["left_out"]) == (168, 172, 0.942, {"n": 94, "approved": 88})
    assert by["Pharmacy / Weight Control"]["verdict"] == "suggest"
    assert by["Pharmacy / Weight Control"]["approve_every"]["floor"] < 0.90


def test_no_fact_holds_a_verdict_word(built):
    out, _, _ = built
    for part in ("train", "test"):
        for c in adapter.read(out / f"{part}.jsonl"):
            low = c["facts"].lower()
            assert not any(w in low for w in ("medically necessary", "overturn", "upheld", "final result", "should be")), c["id"]


def test_every_criterion_quote_is_in_its_review(built):
    out, _, crit_dir = built
    cases = {c["id"]: c for c in adapter.read(out / "train.jsonl")}
    crit, labels = criteria.load_model(crit_dir)
    for ctype, items in crit.items():
        for c in items:
            assert c["case_id"] in cases, (ctype, c["key"])
            assert criteria.normal(c["quote"]) in criteria.normal(" ".join(cut.sentences(cases[c["case_id"]]["rationale"])) + " " + cases[c["case_id"]]["rationale"])
    stale = [c for c in cases.values() if c["id"] in labels and labels[c["id"]]["f"] != criteria.facts_hash(c["facts"])]
    assert not stale


def test_shuffled_labels_on_real_data_make_no_rule_green(built):
    out, cfg, crit_dir = built
    crit, labels = criteria.load_model(crit_dir)
    train, test = adapter.read(out / "train.jsonl"), adapter.read(out / "test.jsonl")
    rng = random.Random(3)
    for rows in engine.by_type(train).values():
        flags = [c["approve"] for c in rows]
        rng.shuffle(flags)
        for c, v in zip(rows, flags, strict=True):
            c["approve"] = v
    m = engine.build_map(train, test, engine.find_rules(train, cfg, crit, labels), cfg, labels)
    assert [t["type"] for t in m["types"] if t["verdict"] == "run_alone" and not t["approve_every_case"]] == []
