from orr import linking
from orr.data import POSTMORTEMS


def test_linking_reads_text_only_and_matches_hand_labels():
    q = linking.link_quality()
    assert q["precision"] >= 0.9 and q["recall"] >= 0.9


def test_tags_are_not_used_by_the_linker(monkeypatch):
    before = {c: [p["id"] for p in linking.links_for(c)] for c in linking.GAP_QUERY}
    for p in POSTMORTEMS:
        monkeypatch.setitem(p, "tags", [])
    assert {c: [p["id"] for p in linking.links_for(c)] for c in linking.GAP_QUERY} == before


def test_circuit_breaker_gap_links_both_dependency_outages():
    assert {p["id"] for p in linking.links_for("DEG2")} == {"PM-07", "PM-11"}


def test_repeat_patterns_need_two_postmortems_across_two_services():
    rep = {p["check"] for p in linking.patterns() if p["repeat"]}
    assert rep == {"ALT4", "CAP2", "CAP4", "DEG2", "DEG4"}
    one_off = next(p for p in linking.patterns() if p["check"] == "DEG6")
    assert not one_off["repeat"] and one_off["postmortems"] == ["PM-04"]


def test_open_actions_are_carried_into_the_link():
    pm = next(p for p in linking.links_for("DEG6") if p["id"] == "PM-04")
    assert len(pm["open_actions"]) == 2


def test_check_without_a_query_has_no_links():
    assert linking.links_for("OBS1") == []
