import hashlib
import io
import json
import zipfile

from fastapi.testclient import TestClient

from app import controls, report
from app.main import app, fresh


def visitor():
    c = TestClient(app)
    c.get("/api/state")
    return c


def control(c, cid):
    return next(x for x in c.get("/api/state").json()["controls"] if x["id"] == cid)


def exc(c, cid, key):
    return next(e for e in control(c, cid)["exceptions"] if e["key"] == key)


def test_twelve_controls_and_the_planted_failures():
    c = visitor()
    got = {x["id"]: sorted(e["key"] for e in x["exceptions"]) for x in c.get("/api/state").json()["controls"]}
    assert len(got) == 12
    assert got["IAM-01"] == ["E103", "E131"]
    assert got["CHG-01"] == ["PR-1041", "PR-1133", "PR-1201"]
    assert got["VUL-01"] == ["F-41", "F-42", "F-43"]
    assert got["IR-01"] == ["A-3", "A-4"]
    assert got["VEN-01"] == ["V-04", "V-05", "V-07"]
    assert sorted(k for k, v in got.items() if not v) == ["CHG-02", "IAM-03", "POL-02"]


def test_leaver_key_lived_19_days():
    e = exc(visitor(), "IAM-01", "E103")
    assert "19 days" in e["detail"]
    assert e["end_day"] and {r["table"] for r in e["rows"]} >= {"staff", "aws_access"}


def test_fix_then_rerun_passes_today_and_keeps_the_exception():
    c = visitor()
    before = control(c, "VEN-01")
    assert before["open_now"] == 2
    assert c.post("/api/fix", json={"control": "VEN-01", "key": "V-04"}).status_code == 200
    assert control(c, "VEN-01")["open_now"] == 2, "nothing changes until the test runs"
    c.post("/api/run", json={"control": "VEN-01"})
    after = control(c, "VEN-01")
    assert after["open_now"] == 1
    assert len(after["exceptions"]) == len(before["exceptions"])
    assert after["failed_days"] == before["failed_days"]
    assert exc(c, "VEN-01", "V-04")["end_day"] == "2026-11-30"


def test_every_open_exception_can_be_fixed():
    c = visitor()
    for x in c.get("/api/state").json()["controls"]:
        for e in x["exceptions"]:
            if e["end_day"] is None:
                assert c.post("/api/fix", json={"control": x["id"], "key": e["key"]}).status_code == 200
        c.post("/api/run", json={"control": x["id"]})
        after = control(c, x["id"])
        assert after["open_now"] == 0, x["id"]
        assert len(after["exceptions"]) == len(x["exceptions"]), x["id"]


def test_two_visitors_do_not_see_each_other():
    a, b = visitor(), visitor()
    a.post("/api/fix", json={"control": "VEN-01", "key": "V-04"})
    a.post("/api/run", json={"control": "VEN-01"})
    assert control(a, "VEN-01")["open_now"] == 1
    assert control(b, "VEN-01")["open_now"] == 2


def test_decisions_are_checked():
    c = visitor()
    base = {"control": "CHG-01", "key": "PR-1041"}
    for body, field in [
        ({"kind": "own", "owner": "", "until": "2026-12-14"}, "owner"),
        ({"kind": "own", "owner": "Lead", "until": "2026-01-01"}, "until"),
        ({"kind": "accept", "note": "short", "until": "2026-12-14"}, "note"),
        ({"kind": "accept", "note": "a reason long enough", "until": "2028-01-01"}, "until"),
        ({"kind": "own", "owner": "Lead", "until": "nonsense"}, "until"),
    ]:
        r = c.post("/api/decide", json={**base, **body})
        assert r.status_code == 422 and r.json()["field"] == field, body
    r = c.post("/api/decide", json={**base, "kind": "accept", "note": "a reason long enough", "until": "2027-01-15"})
    assert r.status_code == 200
    assert exc(c, "CHG-01", "PR-1041")["decision"]["until"] == "2027-01-15"
    assert "Risk accepted until Jan 15, 2027" in c.get("/board").text


def test_pack_hashes_match_and_carries_this_copy():
    c = visitor()
    c.post("/api/decide", json={"control": "CHG-01", "key": "PR-1041", "kind": "own", "owner": "=HYPERLINK(1)", "until": "2026-12-14"})
    r = c.get("/api/evidence-pack")
    assert r.headers["cache-control"] == "private, no-store"
    z = zipfile.ZipFile(io.BytesIO(r.content))
    manifest = json.loads(z.read("manifest.json"))
    assert set(manifest) | {"manifest.json"} == set(z.namelist())
    assert all(hashlib.sha256(z.read(n)).hexdigest() == h for n, h in manifest.items())
    assert len([n for n in manifest if n.endswith("sample.csv")]) == 12
    assert "HYPERLINK" in z.read("CHG-01/exceptions.csv").decode()


def test_board_escapes_what_was_typed():
    c = visitor()
    c.post("/api/decide", json={"control": "CHG-01", "key": "PR-1041", "kind": "own", "owner": "<script>x</script>", "until": "2026-12-14"})
    assert "<script>x" not in c.get("/board").text


def test_friction_numbers():
    f = visitor().get("/api/state").json()["friction"]
    assert [x["kind"] for x in f] == ["security review", "exception request"]
    assert sum(x["asked"] for x in f) == 90
    assert all(x["median"] <= x["p90"] and x["open"] is not None for x in f)


def test_tests_that_pass_on_the_sample_catch_a_planted_fault_and_its_fix():
    db = fresh()
    db.execute("update aws_access set mfa_on=null where id=(select min(id) from aws_access where console=1 and staff_id='E111')")
    db.execute("update pull_requests set checks='failed: dependency scan' where id=1088")
    db.execute("delete from acknowledgements where staff_id='E137'")
    for cid in ("IAM-03", "CHG-02", "POL-02"):
        controls.run(db, cid)
        (found,) = report.exceptions(db, cid)
        assert found["end_day"] is None, cid
        controls.fix(db, cid, found["key"])
        controls.run(db, cid)
        (after,) = report.exceptions(db, cid)
        assert after["end_day"] == "2026-11-30" and after["start"] == found["start"], cid


def test_a_record_is_kept_even_if_the_rows_vanish():
    db = fresh()
    db.execute("delete from log_outages")
    controls.run(db, "LOG-01")
    assert len(report.exceptions(db, "LOG-01")) == 2
