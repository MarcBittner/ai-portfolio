import csv
import hashlib
import io
import zipfile
from datetime import datetime

from fastapi.testclient import TestClient

from sealed_gate import data, ed25519, gate
from sealed_gate.api import app

client = TestClient(app)


def run(**choice):
    return client.post("/api/run", json=choice).json()


def test_ed25519_matches_rfc_8032_test_2():
    seed = bytes.fromhex("4ccd089b28ff96da9db6c346ec114e0f5b8a319f35aba624da8cf6ed4fb8a6fb")
    public = bytes.fromhex("3d4017c3e843895a92b70aa74d1b7ebc9c982ccf2ec4968cc0cd55f12af4660c")
    signature = bytes.fromhex("92a009a9f0d4cab8720e820b5f642540a2b27b5416503f8fb3762223ebdb69da085ac1e43e15996e458f3613d0f11d8c387b2eaeb4302aeeb00d291612bb0c00")
    assert ed25519.public_key(seed) == public
    assert ed25519.sign(seed, b"\x72") == signature
    assert ed25519.verify(public, b"\x72", signature)
    assert not ed25519.verify(public, b"\x73", signature)


def test_one_changed_byte_is_refused_and_named():
    for name, blamed in (("values.yaml", "values.yaml"), ("sbom.json", "sbom.json"), ("manifest.json", "manifest.json"), ("manifest.sig", "manifest.json")):
        sent, got = gate.build("2.5.1")[name], gate.received("2.5.1", name)[name]
        assert len(sent) == len(got) and sum(a != b for a, b in zip(sent, got, strict=True)) == 1
        out = run(release="2.5.1", changed=name)
        assert out["decision"] == "refused" and out["signature"]["file"] == blamed and out["findings"] is None
    assert run(release="2.5.1")["signature"]["ok"]


def test_an_image_by_tag_is_refused():
    out = run(release="2.5.2")
    assert out["decision"] == "refused" and "gateway" in out["why"] and "tag" in out["why"]


def test_an_overdue_finding_stops_until_a_dated_deviation():
    out = run(release="2.5.0")
    assert out["decision"] == "stopped" and "CVE-2021-44228" in out["why"]
    deviation = {"finding": "CVE-2021-44228", "reason": "No inbound route; fix is scheduled.", "approver": "A. Sample", "until": "2027-01-14"}
    out = run(release="2.5.0", deviations=[deviation], at_window=True, steps=6)
    assert out["decision"] == "installed"
    assert next(f for f in out["findings"] if f["id"] == "CVE-2021-44228")["status"] == "overdue, deviation recorded"
    for bad, field in (({"reason": "ok"}, "reason"), ({"approver": " "}, "approver"), ({"until": "2026-12-31"}, "until"), ({"until": "2027-03-01"}, "until"), ({"until": "soon"}, "until")):
        r = client.post("/api/run", json={"release": "2.5.0", "deviations": [{**deviation, **bad}]})
        assert r.status_code == 422 and r.json()["error"].startswith(field)


def test_due_dates_follow_the_table_and_the_catalogue():
    assert gate.due_date(3, True, False, "2026-12-22", None)[0] == "2027-01-07"
    assert gate.due_date(2, False, False, "2026-12-15", None)[0] == "2027-06-25"
    assert gate.due_date(4, True, False, "2026-12-29", "2021-12-24") == ("2021-12-24", "VDR-TFR-KEV: the CISA catalogue's due date")
    assert gate.due_date(5, True, True, "2026-12-29", None)[1].count("12 hours") == 1


def test_the_release_waits_for_the_window():
    out = run(release="2.5.1", steps=6)
    assert out["decision"] == "waiting" and out["upgrade"] is None and out["window"]["opens"].startswith("2026-12-31T22:00")
    assert run(release="2.5.1", at_window=True)["decision"] == "ready"
    assert gate.window(datetime.fromisoformat("2027-01-01T01:00:00+00:00"))["open"]
    assert not gate.window(datetime.fromisoformat("2027-01-01T02:00:00+00:00"))["open"]


def test_a_failed_health_check_rolls_back_and_costs_budget():
    good = run(release="2.5.1", at_window=True, steps=6)["upgrade"]
    assert {c["version"] for c in good["cluster"]} == {"2.5.1"} and good["budget"]["spent"] == 0
    bad = run(release="2.6.0", at_window=True, steps=6)
    assert bad["decision"] == "rolled back"
    assert [c["digest"] for c in bad["upgrade"]["cluster"]] == [data.digest(f"{n}-2.4.0") for n in ("gateway", "api", "worker")]
    assert bad["upgrade"]["budget"] == {"slo": 99.9, "days": 30, "minutes": 43.2, "spent": 2.0, "left": 41.2}


def test_downloads_come_from_the_visitors_own_run():
    deviation = {"finding": "CVE-2021-44228", "reason": "=HYPERLINK(1) is only text here", "approver": "+A. Sample", "until": "2027-01-14"}
    choice = {"release": "2.5.0", "deviations": [deviation]}
    rows = list(csv.DictReader(io.StringIO(client.post("/api/poam.csv", json=choice).text)))
    row = next(r for r in rows if r["Finding"] == "CVE-2021-44228")
    assert row["Due"] == "2021-12-24" and row["Deviation reason"].startswith("'=") and row["Deviation approved by"].startswith("'+")
    assert not any(r["Deviation reason"] for r in csv.DictReader(io.StringIO(client.post("/api/poam.csv", json={"release": "2.5.0"}).text)))
    pack = zipfile.ZipFile(io.BytesIO(client.post("/api/evidence.zip", json=choice).content))
    sums = dict(reversed(line.split("  ")) for line in pack.read("SHA256SUMS.txt").decode().splitlines())
    assert set(sums) == set(pack.namelist()) - {"SHA256SUMS.txt"}
    assert all(hashlib.sha256(pack.read(n)).hexdigest() == h for n, h in sums.items())
    assert client.post("/api/poam.csv", json={"release": "2.5.2"}).status_code == 422


def test_wrong_input_names_the_field_and_pages_answer():
    r = client.post("/api/run", json={"release": "9.9"})
    assert r.status_code == 422 and r.json()["error"].startswith("release")
    assert client.post("/api/run", json={"steps": 99}).json()["error"].startswith("steps")
    assert client.get("/health").json() == {"status": "ok"}
    page = client.get("/")
    assert "Sealed release gate" in page.text and "default-src 'self'" in page.headers["content-security-policy"]
    assert client.get("/static/app.js").status_code == 200
    assert data.RULE_URL.startswith("https://www.fedramp.gov/")
