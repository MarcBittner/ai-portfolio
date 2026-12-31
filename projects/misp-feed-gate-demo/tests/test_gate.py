import hashlib
import io
import json
import zipfile
from datetime import date

from fastapi.testclient import TestClient

from feedgate import core, data
from feedgate.api import app

ASK = {"event": data.SAMPLE_JSON, "as_of": data.AS_OF}


def test_screening_keeps_the_hostile_indicators_and_holds_the_noise():
    a = TestClient(app).post("/api/screen", json=ASK).json()
    kept = [r["value"] for r in a["rows"] if r["keep"]]
    assert kept == ["203.0.113.45", "update-cdn.badhost.example", "http://files.badhost.example/inv/loader.bin",
                    data.DROPPER, "login.secure-portal.example"]
    assert all(r["reason"] for r in a["rows"] if not r["keep"])
    assert (a["replay"]["screened"], a["replay"]["everything"]) == (14, 754)
    assert "8.8.8.8" not in a["files"]["suricata.rules"] + a["files"]["cti_indicators.csv"]
    assert 'content:".update-cdn.badhost.example"' in a["files"]["suricata.rules"]
    assert data.DROPPER in a["files"]["hashes.yar"]


def test_analyst_override_reaches_the_rules_and_the_bundle_checks_out():
    c = TestClient(app)
    r = c.post("/api/bundle", json={**ASK, "overrides": {"8": "keep", "0": "hold"}})
    z = zipfile.ZipFile(io.BytesIO(r.content))
    rules = z.read("suricata.rules").decode()
    assert "198.51.100.7" in rules and "203.0.113.45" not in rules
    for line in z.read("SHA256SUMS").decode().splitlines():
        digest, name = line.split("  ")
        assert hashlib.sha256(z.read(name)).hexdigest() == digest


def test_text_from_an_event_cannot_break_out_of_a_rule():
    event = {"Event": {"info": 'x"; sid:1;)\nalert ip any any', "Attribute": [
        {"type": "ip-dst", "value": "203.0.113.9", "to_ids": True, "comment": '=cmd()|"; pass'},
        {"type": "url", "value": 'http://bad.example/a";sid:9;', "to_ids": True},
        {"type": "domain", "value": 'a.example"; drop', "to_ids": True}]}}
    result = core.screen(json.dumps(event), date(2026, 12, 30), {"2": "keep"})
    out = core.files(result)
    lines = out["suricata.rules"].splitlines()
    assert len(lines) == 2 and all(line.count("sid:") == 1 and line.count('"') in (2, 6) for line in lines)
    assert "drop" not in out["suricata.rules"] and ",=cmd" not in out["cti_indicators.csv"]


def test_bad_input_names_the_field():
    c = TestClient(app)
    for event in ("{", "[]", '{"Event": {}}'):
        r = c.post("/api/screen", json={**ASK, "event": event})
        assert r.status_code == 422 and r.json()["detail"].startswith("event:")
    assert c.post("/api/screen", json={**ASK, "event": "x" * 400_000}).status_code == 413
