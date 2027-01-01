import tempfile

import pytest
from fastapi.testclient import TestClient

from callproof import main
from callproof.main import app

web = TestClient(app, raise_server_exceptions=False)
KINDS = ("outside", "sbc", "firewall", "contacts", "flow")


def sample(ticket):
    return {k: web.get(f"/api/tickets/{ticket}/evidence/{k}").content for k in KINDS}


def check(files, **more):
    captures = {k: (f"{k}.pcap", files[k]) for k in ("outside", "sbc") if files.get(k) is not None}
    return web.post("/api/check", files=captures or {"x": b""},
                    data={k: files[k] for k in ("firewall", "contacts", "flow") if files.get(k)} | more)


def test_downloaded_evidence_gives_the_same_verdict_when_loaded_back():
    for ticket in ("refresh", "lakeside", "silent", "cut", "greeting", "choppy"):
        shown = web.post(f"/api/tickets/{ticket}", json={}).json()
        (call,) = check(sample(ticket)).json()["calls"]
        assert call["verdict"] == shown["verdict"]


def test_downloads_are_not_kept_by_a_shared_cache():
    for kind in KINDS:
        answer = web.get(f"/api/tickets/cut/evidence/{kind}")
        assert answer.headers["cache-control"] == "private, no-store"
        assert "attachment" in answer.headers["content-disposition"]


@pytest.mark.parametrize(("change", "words"), [
    ({"fw_sip_sources": "hello"}, "not an IPv4 address"), ({"fw_sip_sources": "  "}, "at least one"),
    ({"sbc_rtp_low": 20001}, "lower to a higher"), ({"fw_rtp_high": 99999}, "less than or equal to 65535"),
    ({"udp_flood_pps": 0}, "greater than"), ({"peak_calls": "many"}, "valid integer")])
def test_wrong_settings_are_explained(change, words):
    answer = web.post("/api/replay", json=change)
    assert answer.status_code == 422 and words in answer.json()["detail"]


def test_wrong_files_are_explained():
    good = sample("cut")
    for files, words in (({}, "at least one capture"), ({"outside": b"PK\x03\x04"}, "not a packet capture"),
                         ({"sbc": b""}, "not a packet capture"), ({"sbc": good["sbc"][:24]}, "No call was found"),
                         ({**good, "contacts": "{}"}, "contact record"), ({**good, "firewall": "hello"}, "firewall line"),
                         ({**good, "flow": "[" * 100_000}, "flow log")):
        answer = check(files)
        assert answer.status_code == 422, words
        assert words in answer.json()["detail"]
    assert check(good, ours="10.20.0").status_code == 422
    assert check({"sbc": good["sbc"] + b"\0" * 8_000_000}).status_code == 413


def test_a_large_upload_stays_off_the_disk(monkeypatch):
    def refuse(self):
        raise AssertionError("an upload went to the disk")
    monkeypatch.setattr(tempfile.SpooledTemporaryFile, "rollover", refuse)
    good = sample("cut")
    answer = check({"sbc": good["sbc"] * 6})  # 2 MB; what follows the first file reads as damage
    assert answer.status_code == 422 and "damaged" in answer.json()["detail"]


def test_too_many_large_uploads_are_told_to_wait(monkeypatch):
    monkeypatch.setattr(main, "uploads", main.MAX_UPLOADS)
    answer = check({"sbc": b"x" * 2_000_000})
    assert answer.status_code == 429 and "Try again" in answer.json()["detail"]
    assert web.get("/health").status_code == 200


def test_damaged_captures_never_break_the_service():
    raw = bytearray(sample("lakeside")["sbc"][:6000])
    for at in range(0, len(raw), 7):
        hurt = bytearray(raw)
        hurt[at] ^= 0xFF
        assert check({"sbc": bytes(hurt)}).status_code in (200, 422)


def test_odd_records_never_break_the_service():
    good = sample("greeting")
    for contacts in ('{"ContactId": "x", "CustomerEndpoint": 5}', '{"ContactId": "x", "InitiationTimestamp": 9}', '[{"ContactId": "x"}]'):
        assert check({**good, "contacts": contacts}).status_code == 200
    for flow in ('{"ContactId": "x", "Timestamp": []}', good["flow"].decode().replace('"8000"', "[]")):
        assert check({**good, "flow": flow}).status_code == 200


def test_unknown_ticket_and_no_capture_left():
    assert web.post("/api/tickets/nope", json={}).status_code == 404
    assert web.get("/api/tickets/nope/evidence/sbc").status_code == 404
    answer = web.post("/api/tickets/cut", json={"leave_out": ["outside", "sbc"]})
    assert answer.status_code == 422 and "Keep at least one capture" in answer.json()["detail"]
