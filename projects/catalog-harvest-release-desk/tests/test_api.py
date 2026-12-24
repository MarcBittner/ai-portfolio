import json
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from harvestdesk import gate
from harvestdesk.main import app
from harvestdesk.rules import validate


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture(autouse=True)
def fresh(client):
    client.post("/api/reset", json={})


def get(client, source):
    return client.get(f"/api/sources/{source}").json()


def publish(client, source, fingerprint=None):
    return client.post(f"/api/sources/{source}/publish",
                       json={"fingerprint": fingerprint or get(client, source)["fingerprint"]})


def answer(client, source, kind, value, note=""):
    q = next(q for q in get(client, source)["questions"] if q["kind"] == kind)
    return client.post(f"/api/sources/{source}/answer", json={"question_id": q["id"], "answer": value, "note": note})


def listed(client):
    return {d["identifier"]: d for d in client.get("/data.json").json()["dataset"]}


def action(plan, key):
    return next(i["action"] for i in plan["items"] if i["key"] == key)


def test_short_read_then_recovery_then_release(client):
    p = get(client, "earth")
    assert (p["evidence"]["received"], p["plain"]["removed"], p["desk"]["removed"]) == (60, 36, 0)
    p = client.post("/api/sources/earth/harvest", json={}).json()
    assert p["log"][0].startswith("Going on from page 4")
    assert p["counts"] == {"reject": 1, "retire": 1, "missing": 1, "update": 3, "add": 2, "same": 90}
    assert (action(p, "EO-0050"), action(p, "EO-0077")) == ("retire", "missing")
    before = len(listed(client))
    p = publish(client, "earth").json()
    assert p["publishable"] == 0 and len(listed(client)) == before + 2 - 1
    assert "Withdrawn" in client.get("/api/resolve", params={"id": "EO-0050"}).json()["state"]


def test_renamed_source_keeps_pages_and_the_old_identifier_still_resolves(client):
    old = client.get("/api/resolve", params={"id": "urn:planetary:0001"}).json()
    assert answer(client, "planetary", "match", "same:pa.mars.0046.v2").json()["publishable"] == 13
    assert publish(client, "planetary").status_code == 200
    for name in ("urn:planetary:0001", "pa.mars.0001.v2", "10.5555/pa.0001", "https://doi.org/10.5555/PA.0001"):
        assert client.get("/api/resolve", params={"id": name}).json()["catalog_id"] == old["catalog_id"]
    assert get(client, "planetary")["counts"].get("rekey") is None


def test_opening_a_closed_dataset_needs_a_written_approval(client):
    cid = client.get("/api/resolve", params={"id": "urn:planetary:0047"}).json()["catalog_id"]
    publish(client, "planetary")
    assert cid not in listed(client)
    assert answer(client, "planetary", "access", "allow").status_code == 422
    assert answer(client, "planetary", "access", "allow", "Review 1182").status_code == 200
    publish(client, "planetary")
    assert cid in listed(client)
    release = client.get("/api/board").json()["releases"][0]
    assert release["notes"] == "Review 1182"
    client.post(f"/api/releases/{release['id']}/undo", json={})
    assert cid not in listed(client)


def test_restriction_is_out_before_any_review_and_cannot_be_undone(client):
    r = client.get("/api/resolve", params={"id": "OI-012"}).json()
    assert r["access"] == "non-public" and r["catalog_id"] not in listed(client)
    [release] = client.get("/api/board").json()["releases"]
    assert release["automatic"] and client.post(f"/api/releases/{release['id']}/undo", json={}).status_code == 409


def test_undo_puts_the_catalog_back_exactly(client):
    before = listed(client)
    answer(client, "planetary", "match", "none")
    for source in ("planetary", "challenges"):
        publish(client, source)
    assert listed(client) != before
    for release in client.get("/api/board").json()["releases"]:
        if not release["automatic"]:
            assert client.post(f"/api/releases/{release['id']}/undo", json={}).json()["skipped"] == 0
            assert client.post(f"/api/releases/{release['id']}/undo", json={}).status_code == 409
    assert listed(client) == before


def test_undo_leaves_later_changes_alone(client):
    publish(client, "earth")
    first = client.get("/api/board").json()["releases"][0]["id"]
    client.post("/api/sources/earth/harvest", json={})
    publish(client, "earth")
    assert client.post(f"/api/releases/{first}/undo", json={}).json() == {
        "restored": 3, "skipped": 0, "source": "earth"}
    publish(client, "earth")
    assert client.post(f"/api/releases/{first}/undo", json={}).status_code == 409


def test_public_listing_is_valid_and_uses_permanent_identifiers(client):
    client.post("/api/sources/earth/harvest", json={})
    for source in ("earth", "planetary", "challenges"):
        publish(client, source)
    rows = listed(client)
    assert not any(validate(r) for r in rows.values())
    assert all(k.startswith("cat-") for k in rows) and {r["accessLevel"] for r in rows.values()} == {"public"}


def test_two_people_publish_the_same_plan_once(client):
    mark = get(client, "challenges")["fingerprint"]
    with ThreadPoolExecutor(4) as pool:
        codes = sorted(r.status_code for r in pool.map(lambda _: publish(client, "challenges", mark), range(4)))
    assert codes == [200, 409, 409, 409]


def test_a_rule_changed_by_someone_else_stops_an_old_plan(client):
    client.post("/api/sources/earth/harvest", json={})
    mark = get(client, "earth")["fingerprint"]
    client.put("/api/policy", json={"nights": 1, "limit_percent": 1})
    assert publish(client, "earth", mark).status_code == 409
    p = get(client, "earth")
    assert [q["kind"] for q in p["questions"]] == ["mass"]  # 2 of 96 is 2.1%
    assert answer(client, "earth", "mass", "allow", "Ticket 7").json()["counts"]["retire"] == 2


@pytest.mark.parametrize("source, fault, got", [("earth", "empty_page", 60), ("planetary", "cut_off", 29),
                                                ("challenges", "dropped", 20)])
def test_every_fault_ends_with_no_guessed_removal(client, source, fault, got):
    p = client.post(f"/api/sources/{source}/harvest", json={"fault": fault}).json()
    assert (p["evidence"]["complete"], p["evidence"]["received"]) == (False, got)
    assert all("withdrawn" in i["why"] for i in p["items"] if i["action"] == "retire")
    assert client.post(f"/api/sources/{source}/harvest", json={}).json()["evidence"]["complete"]


def test_wrong_requests_get_a_plain_reason(client):
    for method, path, body, code in [
        ("GET", "/api/sources/none", None, 404), ("POST", "/api/sources/earth/harvest", {"fault": "x"}, 422),
        ("POST", "/api/sources/earth/publish", {}, 422), ("POST", "/api/releases/999/undo", {}, 404),
        ("PUT", "/api/policy", {"nights": 0, "limit_percent": 5}, 422), ("GET", "/api/resolve?id=nope", None, 404),
        ("POST", "/api/sources/earth/answer", {"question_id": "match:x", "answer": "none"}, 409),
    ]:
        reply = client.request(method, path, json=body)
        assert reply.status_code == code and reply.json()["error"], path


# --- the reader's own file ---

def own(client, before, after, **kw):
    text = [x if isinstance(x, str) else json.dumps(x) for x in (before, after)]
    return client.post("/api/check", json={"before": text[0], "after": text[1], "nights": 2, "limit_percent": 10} | kw)


def test_own_file_is_planned_with_the_same_rules_and_not_stored(client):
    live = client.get("/api/sources/earth/live").json()
    board = client.get("/api/board").json()
    short = {"dataset": live["dataset"][:90]}
    assert own(client, live, short, declared=96).json()["counts"] == {"unread": 6, "same": 90}
    assert own(client, live, short).json()["counts"]["unread"] == 6
    assert own(client, live, short, declared=90, missed=1).json()["counts"] == {"retire": 6, "same": 90}
    asked = own(client, live, short, declared=90, missed=1, limit_percent=5).json()["questions"][0]
    again = own(client, live, short, declared=90, missed=1, limit_percent=5, answers={asked["id"]: "allow"},
                notes={asked["id"]: "Ticket 7"}).json()
    assert again["counts"]["retire"] == 6
    assert client.get("/api/board").json() == board


@pytest.mark.parametrize("text, part", [
    ("{", "line 1"), ("3", "dataset"), ('{"a": 1}', "dataset"), ("[NaN]", "safely"), ('["\\ud800"]', "safely"),
    ("[" * 100_000, "New harvest"), (json.dumps([{}] * 501), "at most 500"),
])
def test_unreadable_files_are_refused_with_a_reason(client, text, part):
    reply = own(client, [], text)
    assert reply.status_code == 422 and part in reply.json()["error"]


def test_odd_rows_do_not_break_the_check(client):
    odd = [None, 1, [], {"identifier": 5}, {"identifier": "a", "title": 3, "distribution": [1], "temporal": {}},
           {"identifier": "b", "title": "<b>x</b>", "keyword": [None], "accessLevel": [], "contactPoint": []}]
    live = [{"identifier": "x", "title": ["y"], "modified": 7, "distribution": {}}]
    assert own(client, live, odd, declared=6).json()["counts"]["reject"] == 6


def test_the_same_rules_run_as_a_pipeline_step(client, tmp_path, capsys):
    live = client.get("/api/sources/earth/live").json()
    a, b = tmp_path / "live.json", tmp_path / "new.json"
    a.write_text(json.dumps(live))
    b.write_text(json.dumps({"dataset": live["dataset"][:60]}))
    assert gate.main([str(a), str(b), "--declared", "96"]) == 3
    assert "36 datasets look deleted" in capsys.readouterr().out
    assert gate.main([str(a), str(a), "--declared", "96"]) == 0
    b.write_text("{")
    assert gate.main([str(a), str(b)]) == 2


def test_the_note_to_the_source_lists_each_problem_and_claims_nothing_else(client):
    note = get(client, "challenges")["note"]
    assert all(k in note for k in ("OI-012", "OI-026", "OI-041", "mediaType")) and "OI-008" not in note


def test_own_file_approval_of_wider_access_needs_a_note_too(client):
    closed = client.get("/api/sources/challenges/live").json()["dataset"][:1]
    closed[0] |= {"accessLevel": "non-public", "rights": "Held."}
    opened = [closed[0] | {"accessLevel": "public"}]
    qid = own(client, closed, opened, declared=1).json()["questions"][0]["id"]
    bare = own(client, closed, opened, declared=1, answers={qid: "allow"})
    assert bare.status_code == 422 and "who approved" in bare.json()["error"]
    noted = own(client, closed, opened, declared=1, answers={qid: "allow"}, notes={qid: "Ticket 7"}).json()
    assert noted["counts"] == {"update": 1} and noted["questions"][0]["note"] == "Ticket 7"


@pytest.mark.parametrize("number", ["1e999", "-1e999"])
def test_a_number_too_large_to_hold_is_refused(client, number):
    reply = own(client, [], f'[{{"identifier": "a", "x": {number}}}]')
    assert reply.status_code == 422 and "safely" in reply.json()["error"]


def test_an_impossible_release_number_is_not_a_crash(client):
    assert client.post("/api/releases/999999999999999999999/undo", json={}).status_code == 422


@pytest.mark.parametrize("path, body, said", [
    ("/api/check", {"before": "x" * 1_000_001, "after": "[]", "nights": 2, "limit_percent": 10}, "Live now"),
    ("/api/check", {"before": "[]", "after": "[]", "nights": 2, "limit_percent": 10, "declared": 2_000_000},
     "Records the source says it holds"),
])
def test_a_refused_field_is_named_as_the_page_names_it(client, path, body, said):
    error = client.post(path, json=body).json()["error"]
    assert error.startswith(said) and "Input should" not in error and "String should" not in error


def test_one_missing_dataset_is_spoken_of_in_the_singular(client):
    live = client.get("/api/sources/challenges/live").json()["dataset"]
    head = own(client, live, live[1:], declared=len(live)).json()["verdict"]["head"]
    assert head.startswith("1 dataset looks deleted.")
