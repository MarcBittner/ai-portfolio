import io
from datetime import date

import hcl2
import pytest
from fastapi.testclient import TestClient

from estatedesk import accounts, certs, edge
from estatedesk.app import app

client = TestClient(app)


def parse(text):
    return hcl2.load(io.StringIO(text))


@pytest.mark.parametrize("san,host,ok", [
    ("*.example.com", "api.example.com", True),
    ("*.example.com", "api.data.example.com", False),
    ("*.example.com", "example.com", False),
    ("example.com", "EXAMPLE.com", True),
])
def test_wildcard_covers_one_label(san, host, ok):
    assert certs.covers(san, host) is ok


def test_inventory_finds_each_problem():
    res = certs.review(certs.INVENTORY, 30, date(2026, 1, 1))
    codes = {r["host"]: {f["code"] for f in r["findings"]} for r in res["rows"]}
    assert "mismatch" in codes["api.data.example.com"]
    assert {"expiring", "stale"} <= codes["portal.example.com"]
    assert "expired" in codes["support.example.com"]
    assert "unused" in codes["download.example.net"]
    assert codes["sso.example.com"] == set()


def test_certificate_fix_over_http():
    body = {"host": "files.example.com", "window": 45}
    res = client.post("/api/certificates/fix", json=body).json()
    assert "CHANGE NOTICE" in res["notice"] and res["steps"]
    parse(res["terraform"])
    assert "threshold           = 45" in res["terraform"]
    assert client.post("/api/certificates/fix", json={"host": "nope"}).status_code == 404


def test_renewed_but_not_deployed_attaches_instead_of_reissuing():
    res = client.post("/api/certificates/fix", json={"host": "portal.example.com"}).json()
    assert "aws_lb_listener_certificate" in res["terraform"] and 'resource "aws_acm_certificate"' not in res["terraform"]
    parse(res["terraform"])


def test_loose_rules_miss_the_attacks():
    res = edge.replay(edge.Rules())
    assert res["attack_matched"] == 0 and res["good_matched"] == 0


def test_tight_rules_hit_the_batch_client_until_allowed():
    tight = {"login_limit": 50, "api_limit": 300, "block_scripts": True, "block_sqli": True}
    res = edge.replay(edge.Rules(**tight))
    rows = {r["kind"]: r for r in res["rows"]}
    assert rows["batch"]["matched"] == 640
    assert rows["slow"]["matched"] == 0
    assert rows["injection"]["matched"] == rows["injection"]["requests"]
    allowed = edge.replay(edge.Rules(**tight, allow=["203.0.113.40"]))
    assert allowed["good_matched"] == 0 and allowed["attack_matched"] == res["attack_matched"]


def test_rate_limit_counts_a_sliding_window():
    reqs = [{"t": t, "kind": "customer", "ip": "198.51.100.1", "path": "/login", "ua": "x", "query": ""}
            for t in [0] * 10 + [299, 600]]
    assert edge.replay(edge.Rules(login_limit=10), reqs)["good_matched"] == 1


@pytest.mark.parametrize("mode", ["count", "block"])
def test_waf_terraform_parses(mode):
    plan = client.post("/api/edge/replay", json={"block_scripts": True, "block_sqli": True, "mode": mode,
                                                 "allow": ["203.0.113.0/24"]}).json()
    acl = parse(plan["terraform"])
    assert len(acl["resource"]) == 2


def test_bad_allow_entry_is_rejected():
    assert client.post("/api/edge/replay", json={"allow": ["client-a"]}).status_code == 422


def test_overlap_blocks_the_move_and_a_free_range_clears_it():
    bad = accounts.assess(accounts.Move(workload="portal", target="prod", cidr="10.0.16.0/20"))
    assert bad["blocked"] and not bad["terraform"]
    good = accounts.assess(accounts.Move(workload="portal", target="prod", cidr="10.20.16.0/20"))
    assert not good["blocked"]
    parse(good["terraform"])


def test_dmz_needs_its_dependency_moved_first():
    move = {"workload": "files", "target": "dmz", "cidr": "10.50.0.0/20"}
    assert client.post("/api/accounts/assess", json=move).json()["blocked"]
    assert not client.post("/api/accounts/assess", json={**move, "moved": ["jobs"]}).json()["blocked"]
    assert client.post("/api/accounts/assess", json={**move, "cidr": "10.50.0.1/20"}).status_code == 422


def test_page_and_health():
    assert client.get("/health").json() == {"status": "ok"}
    assert "AWS estate change desk" in client.get("/").text
