import re
from pathlib import Path

from fastapi.testclient import TestClient

from certgate import release
from certgate.api import app

SAVED = Path(release.__file__).parent / "rules"
client = TestClient(app)


def flat(text):
    return re.sub(r"\s+", " ", text)


def test_every_quote_stands_word_for_word_in_the_saved_rule():
    for rule in release.RULES.values():
        saved = flat((SAVED / rule["file"]).read_text(encoding="utf-8"))
        for quote in rule["quotes"]:
            assert flat(quote) in saved, f"{rule['cite']}: {quote}"


def test_at_most_six_rules_and_the_table_names_only_them():
    assert len(release.RULES) <= 6
    assert {c["rule"] for c in release.CHANGES} - {None} == set(release.RULES)
    assert sorted(p for c in release.CHANGES for p in c["proofs"]) == sorted(release.PROOFS)


def test_first_visit_stops_on_the_unaudited_sign_in():
    got = client.post("/api/check", json={}).json()
    assert got["verdict"] == "stop"
    assert [r["id"] for r in got["changes"] if r["state"] == "hold"] == ["signin"]
    assert got["why"] == "1 of 8 changes is missing something a rule needs: change 2."


def test_attaching_the_audit_turns_stop_into_ship():
    got = client.post("/api/check", json={"attached": release.FIRST + ["epcs-audit"]}).json()
    assert got["verdict"] == "ship"
    assert "6 have what their rule needs, 2 touch none" in got["why"]


def test_taking_the_change_out_turns_stop_into_ship():
    got = client.post("/api/check", json={"removed": ["signin"]}).json()
    assert got["verdict"] == "ship" and "All 7 changes" in got["why"]


def test_every_proof_is_needed():
    everything = set(release.PROOFS)
    for proof in everything:
        assert release.check(attached=everything - {proof})["verdict"] == "stop", proof


def test_a_change_without_a_rule_never_holds_and_an_empty_release_does_not_ship():
    states = {r["id"]: r["state"] for r in release.check(attached=[])["changes"]}
    assert states["colour"] == states["typo"] == "none"
    assert release.check(removed=[c["id"] for c in release.CHANGES])["verdict"] == "empty"


def test_a_long_list_is_refused_and_nothing_is_kept_between_visitors():
    assert client.post("/api/check", json={"removed": ["x"] * 21}).status_code == 422
    client.post("/api/check", json={"removed": ["signin"]})
    assert client.post("/api/check", json={}).json()["verdict"] == "stop"


def test_page_and_health():
    assert client.get("/health").json() == {"ok": True}
    assert "Can this software update ship" in client.get("/").text
