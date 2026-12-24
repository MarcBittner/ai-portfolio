import pytest

from connectorproof import engine, handover, propose, sample
from connectorproof.engine import BadInput
from connectorproof.prove import better_keys, prove, twins

from .conftest import SMALL, row, small


def by_id(result):
    return {c["id"]: c for c in result["checks"]}


def test_the_sample_fails_for_the_reasons_built_into_it(docs, spec):
    # 118 findings: 18 in the repository that timed out, 8 fixed, so 92 are still there; 50 of those moved seven lines.
    r = prove(*docs, spec)
    c = by_id(r)
    assert {k: v["bad"] for k, v in c.items()} == {"stable": 50, "unique": 0, "closing": 18, "severity": 2, "secrets": 4, "lands": 0}
    assert r["still_there"] == 118 - 18 - 8
    assert c["stable"]["blame"] == {"line": 50}
    # Closed: 50 moved, 18 never scanned, 8 really fixed. Opened: 50 moved and 3 new; 2 new ones are held.
    assert r["replay"] == {"first_open": 118, "rows": [118, 97], "open": 53, "duplicates": 50, "close": 76, "wrong": 68, "left_open": 0, "held": 2, "again": 0}


def test_twins_match_the_truth_the_sample_was_built_with(docs, spec):
    a, b = (engine.records(d, spec) for d in docs)
    pairs, skipped = twins(a, b, spec)
    truth = {}
    start = 0
    for repo, (_, count) in sample.REPOS.items():
        for n in range(count):
            truth[start + n] = (repo, n)
        start += count
    kept = [t for t in truth.values() if t[0] != sample.TIMED_OUT and t not in sample.FIXED]
    assert skipped == 0
    assert {truth[i]: kept[j] for i, j in pairs.items()} == {t: t for t in kept}


def test_dropping_the_line_trades_duplicates_for_lost_findings(docs, spec):
    c = by_id(prove(*docs, {**spec, "key": ["check.id", "repo", "file"]}))
    assert c["stable"]["ok"]
    assert c["unique"]["bad"] > 100


def test_the_row_id_looks_unique_and_never_comes_back(docs, spec):
    r = prove(*docs, {**spec, "key": ["uid"]})
    assert by_id(r)["unique"]["ok"]
    assert by_id(r)["stable"]["bad"] == 92


def test_the_search_finds_a_key_that_holds(docs, spec):
    best = better_keys(*(engine.records(d, spec) for d in docs), spec)[0]
    assert (best["lost"], best["moved"]) == (0, 0)
    assert "line" not in best["key"]
    assert "uid" not in best["key"]
    r = prove(*docs, {**spec, "key": best["key"]})
    assert by_id(r)["stable"]["ok"] and by_id(r)["unique"]["ok"]


def test_the_repaired_connector_passes_and_does_only_what_changed(docs, good):
    r = prove(*docs, good)
    assert r["ok"]
    assert r["replay"] == {"first_open": 118, "rows": [118, 97], "open": 5, "duplicates": 0, "close": 8, "wrong": 0, "left_open": 18, "held": 0, "again": 0}


def test_equal_rows_are_one_finding_listed_twice_and_not_a_loss():
    rows = [row(), row(), row(path="b.py")]
    assert by_id(prove(small(rows), small(rows, at="2026-01-02"), SMALL))["unique"]["ok"]


def test_a_fixed_finding_is_not_taken_for_a_new_one_elsewhere():
    a = small([row(), row(path="z.py", line=5)])
    b = small([row(), row(path="b.py", line=70, title="other")], at="2026-01-02")
    r = prove(a, b, SMALL)
    assert r["still_there"] == 1
    assert (r["replay"]["open"], r["replay"]["duplicates"], r["replay"]["close"], r["replay"]["wrong"]) == (1, 0, 1, 0)


def test_closing_without_knowing_what_was_scanned_fails():
    docs = small([row(), row(path="b.py")]), small([row()], at="2026-01-02")
    assert by_id(prove(*docs, {**SMALL, "coverage": None, "missing": "close"}))["closing"]["bad"] == 1
    assert by_id(prove(*docs, {**SMALL, "coverage": None, "missing": "close_if_scanned"}))["closing"]["ok"]


def test_swapped_and_empty_exports_are_named(docs, spec):
    with pytest.raises(BadInput, match="swapped"):
        prove(docs[1], docs[0], spec)
    with pytest.raises(BadInput, match="at least one finding"):
        prove(small([row()]), small([]), SMALL)
    with pytest.raises(BadInput, match='no list of findings at "rows"'):
        prove(docs[0], docs[1], SMALL)


def test_exports_with_nothing_in_common_prove_nothing():
    r = prove(small([row()]), small([row(rule="R9", path="q.py")], at="2026-01-02"), SMALL)
    assert not by_id(r)["stable"]["ok"]
    assert "no finding in common" in by_id(r)["stable"]["says"]


def test_a_single_unchanged_finding_is_recognised():
    r = prove(small([row()]), small([row()], at="2026-01-02"), SMALL)
    assert (r["still_there"], r["ok"]) == (1, True)


def test_findings_that_were_not_compared_do_not_pass():
    def many(shift):
        return [row(path=f"p{i}", line=i + shift, title=f"t{i}") for i in range(201)]
    r = prove(small(many(0)), small(many(1), at="2026-01-02"), SMALL)
    assert r["not_judged"] == 201
    assert not by_id(r)["stable"]["ok"] and not r["ok"]


def test_leaving_everything_open_is_not_called_unscanned(docs, good):
    kept = {**good, "missing": "keep"}
    r = prove(*docs, kept)
    assert r["replay"]["left_open"] == 26
    assert "not scanned" not in by_id(r)["closing"]["says"]
    assert "not scanned" not in handover.notes(kept, r)


def test_a_sarif_file_can_be_repaired_until_it_passes():
    def sarif(shift):
        return {"runs": [{"results": [
            {"ruleId": "R1", "level": "error", "message": {"text": f"m{i}"}, "locations": [{"physicalLocation": {"artifactLocation": {"uri": f"f{i % 3}.py"}, "region": {"startLine": i * 9 + shift}}}]}
            for i in range(9)]}]}
    a, b = sarif(1), sarif(4)
    spec = propose.by_rules(a)
    assert spec["coverage"] is None  # The findings themselves do not say what was scanned.
    spec = {**spec, "missing": "close_if_scanned"}
    assert by_id(prove(a, b, spec))["lands"]["ok"]
    best = better_keys(engine.records(a, spec), engine.records(b, spec), spec)[0]["key"]
    assert prove(a, b, {**spec, "key": best})["ok"]
