import os
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from soapdesk import note, wssec

os.environ.pop("LLM_GATEWAY_URL", None)
NOW = datetime(2026, 1, 1, tzinfo=UTC)


def signed(**kwargs):
    key, cert = wssec.issue("client.example", NOW - timedelta(days=1), NOW + timedelta(days=1))
    return wssec.sign("CheckEligibility", {"MemberId": "1"}, key, cert, NOW, **kwargs), cert


def code_of(xml, trusted, now=NOW):
    with pytest.raises(wssec.Fault) as fault:
        wssec.verify(xml, trusted, now)
    return fault.value.code


def test_signed_message_verifies_and_each_tamper_faults(tmp_path):
    xml, cert = signed()
    wssec.write_truststore(tmp_path / "t.p12", [cert])
    trusted = wssec.read_truststore(tmp_path / "t.p12")
    assert wssec.verify(xml, trusted, NOW)[1] == {"MemberId": "1"}
    assert code_of(xml, []) == "wsse:FailedAuthentication"
    assert code_of(xml.replace(b">1<", b">2<"), trusted) == "wsse:FailedCheck"
    assert code_of(xml, trusted, NOW + timedelta(hours=1)) == "wsu:MessageExpired"
    assert code_of(xml, trusted, NOW + timedelta(days=2)) == "wsse:FailedCheck"
    later = xml.replace(b"00:05:00Z", b"23:05:00Z")
    assert code_of(later, trusted) == "wsse:FailedCheck"
    assert code_of(b"<a/>", trusted) == "wsse:InvalidSecurity"


def test_note_that_invents_or_weakens_is_dropped():
    facts = {"service": "S", "fault": "F", "failed_check": "c", "detail": "d 5", "next_step": "n"}
    good = note.draft(facts, model=lambda f, v: ("S failed with F after 5.", "m"))
    assert good["by"] == "m"
    bad = note.draft(facts, model=lambda f, v: ("Disable the check for 99 hours.", "m"))
    assert len(bad["rejected"]) == 2 and bad["note"] == note.template(facts)


def test_guided_path_end_to_end():
    if not os.environ.get("DATABASE_URL"):
        pytest.fail("DATABASE_URL is required")
    from soapdesk.app import app

    with TestClient(app) as client:
        def do(action, arg=""):
            r = client.post(f"/api/do/{action}", params={"arg": arg})
            assert r.status_code == 200, r.text
            return r.json()

        client.post("/api/reset")
        s = do("send")
        assert s["call"]["fault"] == "wsse:FailedCheck"
        assert client.post("/api/handover").json()["by"].startswith("written by code")
        do("new-certificate")
        do("switch-signing")
        assert do("send")["call"]["fault"] == "wsse:FailedAuthentication"
        do("import-certificate")
        assert do("send")["call"]["status"] == 200

        do("back-up")
        s = do("test-restore")
        assert s["backup"]["exit"] == 0 and not s["restore"]["ok"]
        assert [t["table"] for t in s["restore"]["tables"] if not t["ok"]] == ["message_log"]
        do("fix-backup-job")
        do("back-up")
        do("damage-backup")
        assert not do("test-restore")["restore"]["ok"]

        for item in ("EX-DB-01", "IAVM-EX-101"):
            s = do("remediate", item)
        assert not any(f["status"] == "overdue" for f in s["findings"])
        assert client.post("/api/do/cut-over").status_code == 409
        assert do("compare")["parity"]["differences"] > 0
        do("fix-mapping")
        assert do("compare")["parity"]["differences"] == 0
        do("back-up")
        s = do("test-restore")
        assert s["restore"]["ok"] and all(g["ok"] for g in s["gates"])
        assert do("cut-over")["cut_over"]

        assert client.post("/soap/eligibility", content=s["call"]["request"]).status_code == 200
        assert client.post("/api/do/remediate", params={"arg": "nope"}).status_code == 404
