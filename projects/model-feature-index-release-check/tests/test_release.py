from fastapi.testclient import TestClient

from relcheck import release
from relcheck.api import app

GOOD = {"join": "as_of", "refresh_days": 1, "rebuilt": True, "probes": 8,
        "peak_rps": 40, "cache_hit": 0.3, "max_replicas": 12}
BAD = GOOD | {"join": "latest", "refresh_days": 30, "rebuilt": False, "probes": 2, "max_replicas": 2}


def failed(settings):
    return {g["name"] for g in release.check(**settings)["gates"] if not g["ok"]}


def test_leaky_stale_release_fails_every_check():
    assert len(failed(BAD)) == 5


def test_each_fix_clears_its_own_check():
    assert failed(GOOD) == set()
    assert failed(GOOD | {"rebuilt": False}) == {"Search finds the right notes"}
    assert failed(GOOD | {"max_replicas": 2}) == {"Latency at peak"}
    assert "Training data is point-in-time" in failed(GOOD | {"join": "latest"})
    assert "Online store matches training" in failed(GOOD | {"refresh_days": 30})


def test_only_a_passing_release_is_promoted_and_rollback_restores():
    c, h = TestClient(app), {"x-session": "t"}
    assert c.post("/api/promote", json=BAD, headers=h).status_code == 409
    assert [r["version"] for r in c.post("/api/promote", json=GOOD, headers=h).json()] == [1, 2]
    assert [r["version"] for r in c.post("/api/rollback", headers=h).json()] == [1]


def test_drift_alarm_only_when_the_market_shifts():
    assert not release.monitor("as_of", 1, "usual")["alarm"]
    shifted = release.monitor("as_of", 1, "shifted")
    assert shifted["alarm"] and shifted["worst"] == "procedure_growth"
