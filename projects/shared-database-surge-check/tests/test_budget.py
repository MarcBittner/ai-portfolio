"""Every number here was worked out by hand from the sample files.

Usable: 400 max_connections - 3 superuser_reserved_connections - 2 kept by RDS = 395.
Neighbours at their smallest size, every PHP worker busy, plus one cron connection each:
  rimu 2x10, coastal 2x10, fern 2x15, summit 2x12, delta 2x8, orchard 2x10 = 130
  paper-lane 2x10 = 20 workers behind two PgBouncer pods with 12 each (24), so 20
  7 cron connections (paper-lane's shares its pool: min(21, 24) = 21)          total 157
Requested site at maxReplicas 12: 12 + ceil(25%) = 15 pods x 20 workers + 2 cron = 302.
"""

import pytest

from surgecheck import changes
from surgecheck.artefacts import InputError
from surgecheck.budget import Load, check

SITE = "northbay-hospitals"
LOAD = Load(learners=6000, seconds_between_pages=30, page_ms=600, database_ms=180)


@pytest.fixture
def files():
    return changes.sample()


def requested(files, pods=12):
    return changes.set_max_replicas(files, SITE, pods)


def codes(result):
    return [f.code for f in result.findings if f.blocks]


def test_requested_change_starves_the_neighbours(files):
    r = check(requested(files), SITE, LOAD)
    assert (r.usable, r.neighbours_smallest, r.site_ceiling, r.total) == (395, 157, 302, 459)
    assert r.pods_at_peak == 15
    assert r.first_refused_pod == 12  # (395 - 157 - 2) / 20 = 11.8, so 11 fit
    assert r.verdict == "hold" and codes(r) == ["neighbours"]


def test_today_is_fine_for_the_neighbours_but_too_small_for_the_deadline(files):
    r = check(files, SITE, LOAD)
    assert r.total == 157 + 5 * 20 + 2
    # 6000 / 30 = 200 pages a second x 0.6 s = 120 busy workers; at 70% busy that is 172 workers, 9 pods
    assert (r.workers_needed, r.pods_needed) == (172, 9)
    assert codes(r) == ["too_small"]


def test_all_sites_at_their_ceiling(files):
    # rimu 5x10, coastal 8x10, fern 5x15, summit 5x12, delta 4x8, orchard 4x10 = 337, 6 cron, paper-lane pool 24
    assert check(files, SITE, LOAD).everyone_ceiling == 337 + 6 + 24 + 102


def test_pod_rounding_of_max_surge(files):
    assert check(requested(files, 8), SITE, LOAD).pods_at_peak == 10
    assert check(requested(files, 9), SITE, LOAD).pods_at_peak == 12
    text = files["sites"].replace("maxSurge: 25%", "maxSurge: 1", 1)
    assert check(requested({**files, "sites": text}, 9), SITE, LOAD).pods_at_peak == 10


def test_cap_option_stops_at_the_largest_size_that_fits(files):
    # 8 pods + 2 while a release rolls out = 10 pods, 200 + 2 + 157 = 359; 9 pods would need 12
    opt = {o.id: o for o in changes.options(requested(files), SITE, LOAD)}["cap"]
    assert opt.max_replicas == 8
    assert opt.verdict == "hold" and opt.blocked_by == ["too_small"]
    # 8 x 20 x 70% = 112 busy workers / 0.6 s x 30 s
    assert opt.learners_carried == 5600


def test_fewer_learners_change_the_advice(files):
    small = Load(learners=5000, seconds_between_pages=30, page_ms=600, database_ms=180)
    assert changes.recommend(changes.options(requested(files), SITE, small)).id == "cap"
    assert changes.recommend(changes.options(requested(files), SITE, LOAD)).id == "pool"


def test_bigger_max_connections_needs_a_bigger_instance(files):
    opt = {o.id: o for o in changes.options(requested(files), SITE, LOAD)}["raise"]
    # 459 + 5 kept back = 464. 464 x (10 + 16) MB + 25% of 16 GB = 16160 MB, over 90% of 16384 MB
    assert opt.max_connections == 464 and opt.instance_class == "db.m6g.2xlarge"
    assert opt.verdict == "go"
    only = changes.set_parameter(requested(files), "shared-03", "max_connections", 464)
    r = check(only, SITE, LOAD)
    assert r.memory_mb == 16160 and codes(r) == ["memory"]


def test_pooler_alone_breaks_the_task_lock(files):
    f = changes.apply(requested(files), "pool", SITE, LOAD)
    r = check(f, SITE, LOAD)
    # 200 pages/s x 0.18 s = 36 busy, at 70% that is 52 server connections, 26 on each of two PgBouncer pods
    assert "northbay_hospitals = host=shared-03.internal port=5432 dbname=northbay_hospitals pool_size=26" in f["pgbouncer"]
    assert r.site_ceiling == 52 and r.total == 209
    assert codes(r) == ["task_lock", "cursors"]


def test_pooler_with_site_settings_goes(files):
    f = changes.apply(changes.apply(requested(files), "pool", SITE, LOAD), "site_settings", SITE, LOAD)
    r = check(f, SITE, LOAD)
    assert r.verdict == "go" and codes(r) == []
    assert r.site_ceiling == 52


def test_every_pooler_pod_has_its_own_pool(files):
    f = changes.apply(changes.apply(requested(files), "pool", SITE, LOAD), "site_settings", SITE, LOAD)
    f["sites"] = f["sites"].replace("replicas: 2", "replicas: 10", 1)
    assert check(f, SITE, LOAD).site_ceiling == 260


def test_pool_size_follows_the_load(files):
    f = changes.apply(changes.apply(requested(files), "pool", SITE, LOAD), "site_settings", SITE, LOAD)
    busier = Load(learners=9000, seconds_between_pages=30, page_ms=600, database_ms=180)
    assert codes(check(f, SITE, busier)) == ["too_small", "pool_queue"]
    f = changes.apply(f, "pool", SITE, busier)
    assert "pool_size=39" in f["pgbouncer"]  # 54 busy / 70% = 78, half on each pod
    assert f["pgbouncer"].count("northbay_hospitals = ") == 1


def test_session_pooling_holds_the_connection_for_the_whole_page(files):
    f = changes.apply(requested(files), "pool", SITE, LOAD)
    f["pgbouncer"] = f["pgbouncer"].replace("pool_mode = transaction", "pool_mode = session")
    assert codes(check(f, SITE, LOAD)) == ["pool_queue"]  # 120 busy pages into 52 connections, but locks survive


def test_missing_lock_setting_means_the_database_lock(files):
    f = changes.apply(requested(files), "pool", SITE, LOAD)
    f["config"] = "\n".join(line for line in f["config"].split("\n") if "lock_factory" not in line)
    assert "task_lock" in codes(check(f, SITE, LOAD))
    fixed = changes.apply(f, "site_settings", SITE, LOAD)
    assert check(fixed, SITE, LOAD).verdict == "go"


def test_commented_out_settings_do_not_count(files):
    f = changes.apply(requested(files), "pool", SITE, LOAD)
    good = "$CFG->lock_factory = '\\core\\lock\\db_record_lock_factory';"
    f["config"] = f["config"].replace("$CFG->lock_factory", "// " + good + "\n$CFG->lock_factory")
    assert "task_lock" in codes(check(f, SITE, LOAD))


def test_too_many_clients_for_the_pooler(files):
    f = changes.apply(requested(files), "pool", SITE, LOAD)
    f["pgbouncer"] = f["pgbouncer"].replace("max_client_conn = 500", "max_client_conn = 100")
    assert "pooler_clients" in codes(check(f, SITE, LOAD))


def test_kind_list_from_kubectl(files):
    import yaml

    docs = [d for d in yaml.safe_load_all(files["sites"]) if d]
    as_list = {**files, "sites": yaml.safe_dump({"apiVersion": "v1", "kind": "List", "items": docs})}
    assert check(requested(as_list), SITE, LOAD).total == 459


@pytest.mark.parametrize(
    ("name", "text", "says"),
    [
        ("sites", "a: [", "sites.yaml"),
        ("sites", "", "no Deployment"),
        ("sites", "just words", "no Deployment"),
        ("database", 'resource "x" {', "database.tf"),
        ("database", 'variable "x" {}', "aws_db_instance"),
        ("pgbouncer", "[databases\nx", "pgbouncer.ini"),
    ],
)
def test_bad_input_names_the_file(files, name, text, says):
    with pytest.raises(InputError, match=says):
        check({**files, name: text}, SITE, LOAD)


def test_default_max_connections_formula_and_variables(files):
    formula = files["database"].replace('"400"', '"LEAST({DBInstanceClassMemory/9531392},5000)"')
    assert check({**files, "database": formula}, SITE, LOAD).max_connections == 1802  # 16 GiB / 9531392
    with pytest.raises(InputError, match="instance_class"):
        check({**files, "database": files["database"].replace('"db.m6g.xlarge"', "var.size")}, SITE, LOAD)


def test_no_size_fits_when_the_neighbours_already_fill_the_server(files):
    f = {**files, "database": files["database"].replace('"400"', '"150"')}
    r = check(requested(f), SITE, LOAD)
    assert r.first_refused_pod == 1
    cap = {o.id: o for o in changes.options(requested(f), SITE, LOAD)}["cap"]
    assert cap.available is False


def test_the_patch_applies(files, tmp_path):
    import shutil
    import subprocess

    if not shutil.which("git"):
        pytest.skip("needs git")
    after = changes.apply(changes.apply(requested(files), "pool", SITE, LOAD), "site_settings", SITE, LOAD)
    after = changes.set_parameter(after, "shared-03", "max_connections", 420)
    for key, name in changes.a.NAMES.items():
        (tmp_path / name).write_text(files[key])
    patch = changes.diff(files, after)
    assert patch.count("\n") < 90
    subprocess.run(["git", "apply", "--unsafe-paths", "-"], input=patch, text=True, cwd=tmp_path, check=True)
    for key, name in changes.a.NAMES.items():
        assert (tmp_path / name).read_text() == after[key]
