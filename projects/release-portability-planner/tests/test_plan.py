"""The choice of work, on cases small enough to do by hand."""
from portability.checks import check
from portability.fixes import recipe
from portability.plan import DAYS, plan

TINY = """
apiVersion: v1
kind: PersistentVolumeClaim
metadata: {name: d}
"""


def approve(release, site, kind, subject=None):
    f = next(f for f in check(release, site) if f.kind == kind and subject in (None, f.subject))
    return {"site": site.name, "finding": f.key, "patches": recipe(release, site, f), "by": "rule"}


def names(got, state):
    return {s["name"] for s in got["sites"] if s["state"] == state}


def test_no_days_open_only_the_home_cluster(release, sites):
    got = plan(release, list(sites.values()), 0, DAYS, [])
    assert names(got, "today") == {"Shared cloud US"}
    assert names(got, "opens") == set()


def test_two_days_go_to_the_region_and_the_api_not_to_the_most_common_blocker(release, sites):
    got = plan(release, list(sites.values()), 2, DAYS, [])
    assert set(got["chosen"]) == {"api", "region"}
    assert names(got, "opens") == {"Shared cloud EU"}
    assert got["common_first"]["value"] == 1400  # storage, node and ingress alone open nobody


def test_every_site_counted_as_open_passes_the_check_again(release, sites):
    got = plan(release, list(sites.values()), 14, DAYS, [])
    assert got["days_used"] <= 14
    for s in got["sites"]:
        if s["state"] == "opens":
            assert s["left_after"] == 0 and s["patches"] > 0


def test_site_with_an_undecided_question_is_not_promised(release, sites):
    got = plan(release, list(sites.values()), 100, DAYS, [])
    assert names(got, "decision") == {"National Archive", "Kestrel Defence"}


def test_approval_makes_the_site_reachable_and_changes_the_plan(release, sites):
    archive = sites["National Archive"]
    ok = [approve(release, archive, "shared")]
    got = plan(release, list(sites.values()), 100, DAYS, ok)
    assert "National Archive" in names(got, "opens")
    assert names(got, "decision") == {"Kestrel Defence"}


def test_approval_with_a_refused_patch_counts_for_nothing(release, sites):
    bad = {"site": "National Archive", "finding": approve(release, sites["National Archive"], "shared")["finding"],
           "patches": [{"target": {"kind": "Deployment", "name": "export-worker"}, "ops": [
               {"op": "replace", "path": "/spec/template/spec/volumes/0", "value": {"name": "exports", "emptyDir": {}}}]}],
           "by": "person"}
    got = plan(release, list(sites.values()), 100, DAYS, [bad])
    assert "National Archive" in names(got, "decision")
    assert got["dropped"]


def test_dearer_work_moves_the_days_elsewhere(release, sites):
    base = plan(release, list(sites.values()), 9, DAYS, [])
    dear = plan(release, list(sites.values()), 9, {**DAYS, "identity": 9}, [])
    assert names(base, "opens") != names(dear, "opens")


def test_next_step_names_the_fewest_extra_days_that_open_more(release, sites):
    got = plan(release, list(sites.values()), 2, DAYS, [])
    more = got["next"]
    again = plan(release, list(sites.values()), more["days"], DAYS, [])
    assert again["value"] > got["value"]
    just_less = plan(release, list(sites.values()), more["days"] - 0.5, DAYS, [])
    assert just_less["value"] == got["value"]
