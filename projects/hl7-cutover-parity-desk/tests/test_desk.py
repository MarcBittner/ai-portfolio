import pytest
from fastapi.testclient import TestClient

from paritydesk import hl7
from paritydesk.app import app
from paritydesk.data import FEEDS, FIXES, INTENDED
from paritydesk.desk import compare, objectscript, replay

ACCEPT = {f"{f['id']}:MSH-3": INTENDED["MSH-3"]["reason"] for f in FEEDS}
client = TestClient(app)


def test_draft_mapping_shows_each_planted_fault():
    result = replay(set(), {}, set())
    found = {(f["id"], d["field"]) for f in result["feeds"] for d in f["differences"]}
    assert found == {(v["feed"], v["field"]) for v in FIXES.values()} | {(f["id"], "MSH-3") for f in FEEDS}
    assert not result["go"]


def test_fixes_and_acceptance_make_every_message_match():
    result = replay(set(FIXES), ACCEPT, set())
    assert [f["status"] for f in result["feeds"]] == ["ready"] * 3
    assert all(f["matching"] == f["replayed"] for f in result["feeds"])


def test_cannot_sign_a_feed_with_open_differences():
    result = replay(set(), {}, {f["id"] for f in FEEDS})
    assert not result["go"]
    assert all(f["status"] == "open" for f in result["feeds"])


def test_go_needs_all_three_signed():
    assert replay(set(FIXES), ACCEPT, {"adt", "oru", "orm"})["go"]
    assert not replay(set(FIXES), ACCEPT, {"adt", "oru"})["go"]


def test_a_defect_cannot_be_accepted_away():
    result = replay(set(), {"oru:OBX-8": "fine"}, set())
    flag = next(d for f in result["feeds"] for d in f["differences"] if d["key"] == "oru:OBX-8")
    assert flag["accepted"] == ""


def test_missing_segment_is_one_difference():
    old = FEEDS[1]["messages"][0]["old"]
    new = "\r".join(line for line in old.split("\r") if not line.startswith("NTE"))
    assert [d["field"] for d in compare(old, new)] == ["NTE"]


def test_every_fix_shows_its_objectscript():
    for fix in FIXES:
        assert f'"{fix}"' in objectscript(fix), fix


@pytest.mark.parametrize("message", ["hello", "MSH|^~\\&|A\rnot a segment", "MSH|^~\\&|A"])
def test_bad_message_is_refused_with_a_reason(message):
    response = client.post("/api/transform", json={"feed": "adt", "message": message})
    assert response.status_code == 422 and response.json()["detail"]


def test_transform_accepts_newlines():
    source = FEEDS[0]["messages"][0]["source"]
    response = client.post("/api/transform", json={"feed": "adt", "message": source.replace("\r", "\n"),
                                                   "fixes": ["mrn"]})
    assert response.json()["output"] == hl7.transform("Cutover.AdtToBedBoard", source, ["mrn"])


def test_pages():
    assert client.get("/health").json() == {"ok": True}
    assert "old interface engine" in client.get("/").text
