from closingcheck import folders, measure


def test_both_counts_are_published_for_every_kind():
    report = measure.report()
    assert report["folders"] == 60
    assert len(report["rows"]) == len(measure.KINDS) == 8
    assert sum(r["missed"] for r in report["rows"]) > 0
    assert sum(r["needless"] for r in report["rows"]) > 0
    assert all(r["missed"] <= r["faults"] and r["told"] <= r["missed"] for r in report["rows"])


def test_the_page_seed_is_not_the_one_tuned_on():
    assert folders.PAGE_SEED != folders.TUNED_ON


def test_looking_only_whether_the_paper_is_there_finds_absent_papers_and_no_mismatch():
    rows = {r["name"]: r for r in measure.report()["rows"]}
    assert rows[measure.KINDS["absent"]]["presence_missed"] == 0
    for kind in ("grid", "dates", "insurance", "name", "unsigned", "stale"):
        row = rows[measure.KINDS[kind]]
        assert row["presence_missed"] == row["faults"]
