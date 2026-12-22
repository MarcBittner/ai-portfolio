import csv
import io
import random

import pytest

from leeway import adapter, engine, report

CFG = {"target": 0.9, "strict": 0.95, "split": {"test_years": [2025]}}


def case(i, ctype, approve, facts, year=2024):
    return {"id": f"c{i}", "type": ctype, "year": year, "approve": approve, "facts": facts, "has_facts": True, "attrs": {}, "rationale": facts}


def synthetic(n_train=600, n_test=300, seed=1):
    """A kind with a clean rule and a kind that is a coin toss."""
    rng = random.Random(seed)
    out = []
    for split, n, year in (("train", n_train, 2024), ("test", n_test, 2025)):
        rows = []
        for i in range(n):
            tried = rng.random() < 0.6
            clean = f"Member asks for a repair. {'Receipt attached.' if tried else 'Nothing attached.'}"
            rows.append(case(f"{split}a{i}", "clean", tried, clean, year))
            rows.append(case(f"{split}b{i}", "toss", rng.random() < 0.5, clean, year))
        out.append(rows)
    return out


@pytest.fixture(scope="session")
def mapping():
    train, test = synthetic()
    rules = engine.find_rules(train, CFG, {}, {})
    m = engine.build_map(train, test, rules, CFG, {})
    m["split"] = CFG["split"]
    return m


@pytest.fixture(scope="session")
def artifacts(tmp_path_factory):
    """Built artifacts for a small invented dataset under the dmhc slug, so the API can be driven offline."""
    root = tmp_path_factory.mktemp("artifacts")
    out = root / "dmhc"
    train, test = synthetic()
    adapter.write(out / "train.jsonl", train)
    adapter.write(out / "test.jsonl", test)
    rules = engine.find_rules(train, CFG, {}, {})
    m = engine.build_map(train, test, rules, CFG, {})
    m.update(name="Test export", slug="dmhc", publisher="test", page="", about="", generated=True, split=CFG["split"], built="2026-01-01",
             ingest={"rows_read": 1800, "rejected": {}})
    import json

    (out / "map.json").write_text(json.dumps(m))
    errors = [c for c in train if c["type"] == "toss" and not c["approve"]]
    good = [c for c in train if c["type"] == "toss" and c["approve"]]
    pair = {"denied": errors[0]["id"], "approved": good[0]["id"], "similarity": 0.99, "rule_would_approve_denied": False}
    (out / "pairs.json").write_text(json.dumps({"toss": [pair], "clean": [pair]}))
    report.write(out, m)
    return root


def csv_bytes(rows):
    out = io.StringIO()
    w = csv.writer(out)
    w.writerows(rows)
    return out.getvalue().encode()
