import json

from coachtel import seed
from coachtel.rollup import K, rollup
from coachtel.store import Platform


def test_small_team_is_suppressed_and_excluded_from_org():
    p = Platform()
    r = rollup(p.telemetry)
    assert [g["group"] for g in r["suppressed_groups"]] == ["Legal"]
    assert "Legal" not in {t["team"] for t in r["teams"]}
    assert {c["team"] for c in r["skill_grid"]} == {t["team"] for t in r["teams"]}
    assert r["org"]["n_users"] == 13


def test_opt_out_pushes_a_team_under_k():
    p = Platform()
    support = [u for u in seed.people() if u["team"] == "Support"]
    for u in support[: len(support) - K + 1]:
        p.set_consent(u["uid"], False)
    r = rollup(p.telemetry)
    assert "Support" in [g["group"] for g in r["suppressed_groups"]]
    assert r["org"]["n_users"] == 13 - 4


def test_measurement_recovers_seeded_effects():
    r = rollup(Platform().telemetry)
    by = {t["team"]: t["improvement"] for t in r["teams"]}
    assert by["Platform"]["verdict"] == "sharper"
    assert by["Support"]["verdict"] == "sharper"
    assert by["Sales Ops"]["verdict"] == "no clear change"
    assert by["Sales Ops"]["ci95"][0] < 0 < by["Sales Ops"]["ci95"][1]


def test_payload_has_no_identifiers():
    p = Platform()
    blob = json.dumps(rollup(p.telemetry))
    for u in p.private.execute("SELECT uid, name, pid FROM users"):
        assert u["name"] not in blob and u["pid"] not in blob and f'"{u["uid"]}"' not in blob


def test_rollup_is_deterministic():
    p = Platform()
    assert rollup(p.telemetry) == rollup(p.telemetry)


def test_telemetry_store_cannot_see_private_tables():
    p = Platform()
    names = {r["name"] for r in p.telemetry.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert names == {"events", "consent"}
