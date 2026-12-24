"""The edges of a day, files without an end date, CAs that share a name, and weak CAs."""

import copy
import json
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi.testclient import TestClient

from darksite.main import app
from darksite.network import NetworkIn, load
from darksite.work import Order, Settings, plan, simulate

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from make_sample import Authority, at, name, pem  # noqa: E402

RAW = json.loads((ROOT / "src/darksite/sample.json").read_text())
client = TestClient(app)


def ask(raw=RAW, **edits):
    return client.post("/api/plan", json={"network": raw, "edits": edits})


def outer(trusts, leaf_ca, crls):
    """The sample with another outer CA."""
    raw = copy.deepcopy(RAW)
    for g in raw["gateways"]:
        if g["tunnel"] == "outer":
            g |= {
                "trusts": pem(*(a.cert for a in trusts)),
                "certificate": pem(leaf_ca.gateway(g["name"], "2026-10-01", "2027-10-01")),
                "crls": pem(*crls),
            }
        if g["name"] == "HUB-IN":
            g["trusts"] = raw["gateways"][3]["trusts"]
    return raw


def test_work_on_the_day_a_certificate_ends_is_too_late():
    # The certificate of FLINT-IN ends on June 15 at 00:00. FLINT is reached through its tunnel only.
    orders = {o["id"]: o for o in ask().json()["orders"]}
    assert orders["FLINT-2"]["latest"] == "2027-06-14"
    late = ask(**{"FLINT-2": {"day": "2027-06-15"}}).json()
    assert late["lanes"]["plan"]["dark"]["FLINT"][0]["from"] == "2027-06-15"
    assert "only way in" in next(o for o in late["orders"] if o["id"] == "FLINT-2")["blocked"]


def test_a_repair_on_the_day_of_the_end_still_costs_that_day():
    net = load(NetworkIn(**RAW))
    # The CRLs that RIDGE-1 loads on February 2 live 30 days, so March 4 is the first day without one.
    moved = [Order(o.id, date(2027, 3, 4), o.site, o.steps) if o.id == "RIDGE-2" else o for o in plan(net, Settings())]
    got = simulate(net, sorted(moved, key=lambda o: o.day), Settings())
    assert [(d["from"], d["until"], d["days"]) for d in got.dark["RIDGE"]] == [(date(2027, 3, 4), date(2027, 3, 5), 1)]


def test_each_latest_safe_day_is_the_day_before_the_first_harm():
    got = ask().json()
    for o in got["orders"]:
        day = date.fromisoformat(o["day"])
        while ask(**{o["id"]: {"day": (day + timedelta(days=1)).isoformat()}}).json()["lanes"]["plan"]["days_dark"] == 0:
            day += timedelta(days=1)
        assert o["latest"] == day.isoformat(), o["id"]


def test_a_CA_that_never_ends_and_a_day_far_away_get_an_answer():
    key = ec.generate_private_key(ec.SECP384R1())
    ca = (
        x509.CertificateBuilder()
        .subject_name(name("OUTER-CA-1"))
        .issuer_name(name("OUTER-CA-1"))
        .public_key(key.public_key())
        .serial_number(5)
        .not_valid_before(at("2022-01-01"))
        .not_valid_after(datetime(9999, 12, 31, 23, 59, 59))
        .add_extension(x509.BasicConstraints(True, None), True)
        .sign(key, hashes.SHA384())
    )
    raw = copy.deepcopy(RAW)
    for g in raw["gateways"]:
        if g["tunnel"] == "outer":
            g["trusts"] = pem(ca)
    assert ask(raw).status_code == 200
    for day in ("9999-12-31", "0001-01-01"):
        r = ask(RAW | {"today": day})
        assert r.status_code == 422 and r.json()["error"].startswith("Today:")


def test_two_CAs_with_one_name_are_told_apart():
    old, new = Authority("OUTER-CA", "2022-04-20", "2027-04-20"), Authority("OUTER-CA", "2026-04-20", "2031-04-20")
    raw = outer([old, new], old, [old.crl("2027-01-10"), new.crl("2027-01-10")])
    got = ask(raw).json()
    assert got["lanes"]["plan"]["days_dark"] == 0
    assert "OUTER-CA (ends Apr 20, 2027)" in got["lanes"]["nothing"]["dark"]["FLINT"][0]["why"]


def test_a_new_CA_does_not_take_a_name_that_is_in_use():
    old, new = Authority("OUTER-CA-1", "2022-04-20", "2027-04-20"), Authority("OUTER-CA-2", "2026-04-20", "2031-04-20")
    raw = outer([old, new], old, [old.crl("2027-01-10"), new.crl("2027-01-10")])
    assert ask(raw).json()["orders"][0]["steps"][1].startswith("Add OUTER-CA-3 ")


def test_a_weak_CA_is_named_once():
    weak = Authority("OUTER-CA-1", "2022-04-20", "2029-04-20", ec.SECP256R1())
    found = [f for f in ask(outer([weak], weak, [weak.crl("2027-01-10")])).json()["findings"] if "too weak" in f["text"]]
    assert [f["gateway"] for f in found if "P-256" in f["text"]] == ["OUTER-CA-1", "FLINT-IN"]


def test_broken_json_is_answered_in_words():
    r = client.post("/api/plan", content=b"{bad", headers={"content-type": "application/json"})
    assert r.status_code == 422 and r.json()["error"] == "The request is not JSON that can be read."


@pytest.mark.parametrize("path", ["/", "/app.js", "/api/sample"])
def test_nothing_is_kept_by_a_cache_in_between(path):
    assert client.get(path).headers["cache-control"] in ("no-cache", "private, no-store")
