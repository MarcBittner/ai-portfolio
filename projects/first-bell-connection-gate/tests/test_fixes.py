import pytest

from bellgate import gate
from bellgate.files import read_repo
from bellgate.sample import change_files, main_files


@pytest.fixture(scope="module")
def report():
    return gate.check(change_files(), main_files())


def fix(report, key):
    return next(f for f in report["fixes"] if f["id"] == key)


def test_change_is_held_for_the_neighbours(report):
    v = report["verdict"]
    assert v["level"] == "hold"
    text = " ".join(v["reasons"])
    assert "classroom-api" in text and "overnight-risk-digest" in text


def test_cap_fits_connections_but_not_processor(report):
    # N x 10 + ceil(N / 4) x 10 + 80 + 12 + 6 <= 238: 11 gives 140 + 98 = 238, 12 gives 150 + 98
    f = fix(report, "cap")
    assert f["value"] == 11 and f["level"] == "hold"
    assert "maxReplicas: 11" in f["files"]["apps/filter-api/hpa.yaml"]


def test_raise_to_the_default_of_the_memory_is_still_short(report):
    f = fix(report, "raise")
    # 300 + 80 + 12 + 6 = 398 against 400 - 12 = 388
    assert f["value"] == 400 and f["level"] == "hold"


def test_smaller_pool_fits_but_must_not_be_deployed_at_the_bell(report):
    f = fix(report, "pool")
    # 30 x 2 x p + 98 <= 238: p = 2
    assert f["value"] == 2 and f["level"] == "condition"
    assert any("Do not deploy filter-api" in r for r in f["reasons"])


def test_pooler_ships(report):
    f = fix(report, "pooler")
    # busy 2,600 x 20 ms = 52, x 1.5 / 3 pods = 26, next step of five = 30
    assert f["value"] == 30 and f["level"] == "ship"
    repo = read_repo(f["files"])
    assert next(s for s in repo.services if s.name == "filter-api").via == "pgbouncer"
    assert next(s for s in repo.services if s.name == "classroom-api").via is None


def test_patches_keep_comments_and_touch_one_line(report):
    old, new = change_files(), fix(report, "pool")["files"]
    path = "apps/filter-api/deployment.yaml"
    diff = [(a, b) for a, b in zip(old[path].splitlines(), new[path].splitlines(), strict=True) if a != b]
    assert diff == [('              value: "5"', '              value: "2"')]


def test_restart_is_named_when_the_limit_changes():
    f = change_files()
    f["infra/database.tf"] = f["infra/database.tf"].replace('"250"', '"600"')
    v = gate.check(f, main_files())["verdict"]
    assert v["level"] == "condition" and any("restart" in r for r in v["reasons"])


def test_listen_through_a_transaction_pooler_is_held(report):
    f = dict(fix(report, "pooler")["files"])
    p = "apps/risk-alerts-worker/deployment.yaml"
    f[p] = f[p].replace("value: core-db", "value: pgbouncer")
    v = gate.check(f)["verdict"]
    assert v["level"] == "hold" and any("LISTEN" in r for r in v["reasons"])


def test_session_mode_saves_nothing(report):
    f = dict(fix(report, "pooler")["files"])
    f["apps/pgbouncer/pgbouncer.yaml"] = f["apps/pgbouncer/pgbouncer.yaml"].replace("pool_mode = transaction", "pool_mode = session")
    v = gate.check(f)["verdict"]
    assert v["level"] == "hold" and any("session" in r for r in v["reasons"])


def test_more_traffic_changes_the_advice(report):
    # 30 pods x 125 = 3,750, which is 144% of 2,600
    assert fix(report, "pooler")["breaks_at"] == 145
    at = gate.check(fix(report, "pooler")["files"], traffic=150)
    assert at["verdict"]["level"] == "hold"


# --- the same fixes while the phones ring ---


def test_rolling_out_a_smaller_pool_hangs_when_nothing_is_free():
    r = gate.live(change_files(), [("08:52", "pool")], main_files())
    step = r["steps"][0]
    assert step["finished"] is None
    assert r["recovered_at"] is None


def test_cap_first_then_pooler_recovers():
    r = gate.live(change_files(), [("08:52", "cap"), ("08:55", "pooler")], main_files())
    assert r["steps"][1]["finished"] is not None
    assert "08:55" < r["recovered_at"] <= "09:05"


def test_raising_the_limit_live_drops_everyone():
    r = gate.live(change_files(), [("08:52", "raise")], main_files())
    at = r["times"].index("08:52:15")
    assert r["services"]["filter-api"]["served"][at] == 0


def test_comment_names_what_to_do_before_the_pooler_is_merged(report):
    line = next(x for x in gate.comment(report).splitlines() if "pgbouncer" in x)
    assert "Before you merge: create the secret pgbouncer-users" in line


def test_comment_does_not_speak_of_a_replay_that_was_not_run():
    assert "Replayed" not in gate.comment(gate.check({}))
