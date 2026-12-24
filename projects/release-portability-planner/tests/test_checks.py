"""Each check on the release, and each routine patch proven by checking again."""
import time
from collections import Counter

from conftest import SAMPLE

from portability.checks import check
from portability.fixes import repair, routine
from portability.load import load_release


def kinds(docs, site):
    return Counter(f.kind for f in check(docs, site))


def test_release_fits_the_cluster_it_was_written_for(release, sites):
    assert check(release, sites["Shared cloud US"]) == []


def test_newer_cluster_in_europe_breaks_twice(release, sites):
    # FlowSchema v1beta3 is gone in 1.32, and the backup would leave Europe.
    assert kinds(release, sites["Shared cloud EU"]) == {"api": 1, "region": 1}


def test_air_gapped_archive_worked_out_by_hand(release, sites):
    got = kinds(release, sites["National Archive"])
    assert got == {
        "image": 6,  # api, enricher, export, shipper, graph, backup
        "storage": 1,  # gp3 for the graph; exports has no class that can share, which is its own kind
        "shared": 1, "ingress": 1, "security": 1, "node": 1, "identity": 1, "region": 1,
        "egress": 2,  # model and telemetry
    }


def test_old_cluster_does_not_start_native_sidecars(release, sites):
    assert kinds(release, sites["Harbour Works"])["sidecar"] == 1
    assert "sidecar" not in kinds(release, sites["Meridian Bank"])


def test_api_check_works_in_both_directions(release, sites):
    old = sites["Harbour Works"].model_copy(update={"kubernetes": "1.25"})
    says = [f.says for f in check(release, old) if f.kind == "api"]
    assert says == ["flowcontrol.apiserver.k8s.io/v1beta3 FlowSchema is served from Kubernetes 1.26. This cluster is 1.25."]


def test_routine_patches_clear_every_site_that_needs_no_decision(release, sites):
    for name in ("Shared cloud EU", "Alder Insurance", "Fjord Energy", "Solano Retail", "Meridian Bank", "Harbour Works"):
        found = {f.kind for f in check(release, sites[name])}
        docs, patches, left = repair(release, sites[name], found)
        assert left == [], name
        assert patches and check(docs, sites[name]) == [], name


def test_patches_for_half_the_kinds_leave_the_other_half(release, sites):
    docs, _, left = repair(release, sites["Alder Insurance"], {"storage", "node"})
    assert not {"storage", "node"} & {f.kind for f in left}
    assert {"identity", "ingress"} <= {f.kind for f in left}


def test_no_routine_patch_where_behaviour_would_change(release, sites):
    by_key = {(n, f.kind, f.subject): f for n in sites for f in check(release, sites[n])}
    shared = by_key["National Archive", "shared", "exports"]
    model = by_key["Kestrel Defence", "egress", "MODEL_URL"]
    assert routine(release, sites["National Archive"], shared) is None
    assert routine(release, sites["Kestrel Defence"], model) is None


def test_original_release_is_never_changed(release, sites):
    before = repr(release)
    repair(release, sites["Meridian Bank"], {"image", "security", "egress", "region"})
    assert repr(release) == before


def test_root_user_is_not_waved_through(release, sites):
    api = next(d for d in release if d["kind"] == "Deployment")
    api["spec"]["template"]["spec"]["containers"][0]["securityContext"] = {"runAsUser": 0}
    f = next(f for f in check(release, sites["Meridian Bank"]) if f.kind == "security")
    assert routine(release, sites["Meridian Bank"], f) is None


def test_large_release_is_repaired_quickly(sites):
    text = (SAMPLE / "release.yaml").read_text()
    pod = next(p for p in text.split("\n---\n") if "name: catalog-enricher" in p)
    many = "\n---\n".join([text, *(pod.replace("catalog-enricher", f"worker-{i}") for i in range(180))])
    release, start = load_release(many), time.perf_counter()
    for name in ("Meridian Bank", "Alder Insurance"):
        docs, _, left = repair(release, sites[name], set(kinds(release, sites[name])))
        assert left == []
    assert time.perf_counter() - start < 3
