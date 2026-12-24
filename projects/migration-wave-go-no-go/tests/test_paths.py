"""Internet to data, worked out by hand on estates small enough to draw."""

from conftest import PROJECT, account, as_export, bucket, can_read, design, exception, guarded, public, reg, res, sa, service, wl
from wavegate.assess import assess
from wavegate.estate import load

SIGNER = "module.front.google_project_iam_member.signer"
OPEN = "module.front.google_cloud_run_v2_service.svc"


def signer(kind="project"):
    role, member = "roles/iam.serviceAccountTokenCreator", f"serviceAccount:{sa('front')}"
    if kind == "project":
        return res("front", "google_project_iam_member", "signer", role=role, member=member)
    return res("front", "google_service_account_iam_member", "signer", service_account_id=f"projects/{PROJECT}/serviceAccounts/{sa(kind)}", role=role, member=member)


def estate(sign="project", kind="plan"):
    return load(
        as_export(
            [
                *guarded(),
                account("front"),
                service("front", "INGRESS_TRAFFIC_ALL"),
                public("front"),
                *([signer(sign)] if sign else []),
                account("book"),
                service("book"),
                bucket("book"),
                can_read("book", "book"),
            ],
            kind,
        )
    )


def register(*exceptions):
    return reg(workloads=[wl("front"), wl("book")], designs=[design("front", public=True), design("book", access=["book/book-data"])], exceptions=list(exceptions))


EX_OPEN = exception("EX-1", "ING-ALL", OPEN)
EX_SIGN = exception("EX-2", "IAM-PROJECT", SIGNER)


def open_rules(a):
    return sorted((f.rule, f.workload) for f in a.findings if f.open)


def test_two_valid_exceptions_that_meet_on_one_path_are_blocked():
    a = assess(estate(), register(EX_OPEN, EX_SIGN))
    assert open_rules(a) == []
    [path] = a.paths
    assert (path.entry, path.target, path.exceptions) == ("front", "book/book-data", ["EX-1", "EX-2"])
    assert path.verdict == "combined"
    [need] = a.requirements
    assert need.options == [f"ING-ALL|{OPEN}", f"IAM-PROJECT|{SIGNER}"]
    assert need.workloads == {"front", "book"}


def test_each_exception_alone_leads_nowhere():
    closed = load(as_export([*guarded(), account("front"), service("front"), signer(), account("book"), service("book"), bucket("book"), can_read("book", "book")]))
    assert assess(closed, register(EX_SIGN)).paths == []
    assert assess(estate(sign=None), register(EX_OPEN)).paths == []


def test_moving_the_grant_to_one_account_passes_the_project_rule_and_leaves_the_path_open():
    a = assess(estate("book"), register(EX_OPEN, EX_SIGN))
    assert open_rules(a) == [("ACCESS", "front")]
    [path] = a.paths
    assert path.verdict == "unapproved"
    assert path.hops[1].address.endswith("google_service_account_iam_member.signer")


def test_signing_as_itself_opens_nothing():
    a = assess(estate("front"), register(EX_OPEN))
    assert a.paths == [] and a.requirements == []


def test_once_deployed_the_path_blocks_the_data_not_only_the_entry():
    a = assess(estate("book", "state"), register(EX_OPEN))
    need = next(r for r in a.requirements if r.id.startswith("PATH|"))
    assert need.workloads == {"book"}


def test_editor_on_the_project_can_act_as_every_account():
    grant = res("front", "google_project_iam_binding", "signer", role="roles/editor", members=[f"serviceAccount:{sa('front')}"])
    e = load(as_export([*guarded(), account("front"), service("front", "INGRESS_TRAFFIC_ALL"), public("front"), grant, account("book"), service("book"), bucket("book")]))
    a = assess(e, register(EX_OPEN))
    assert [p.target for p in a.paths] == ["book/book-data"]


def test_designed_public_access_through_the_load_balancer_is_allowed():
    neg = res("front", "google_compute_region_network_endpoint_group", "neg", cloud_run=[{"service": "front"}])
    backend = res("front", "google_compute_backend_service", "be", load_balancing_scheme="EXTERNAL_MANAGED")
    parts = [*guarded(), account("front"), service("front", "INGRESS_TRAFFIC_INTERNAL_LOAD_BALANCER"), public("front"), neg, backend, bucket("book"), can_read("front", "book")]
    ok = assess(load(as_export(parts)), reg(workloads=[wl("front"), wl("book")], designs=[design("front", True, ["book/book-data"]), design("book")]))
    assert [p.verdict for p in ok.paths] == ["designed"] and ok.requirements == []
    undesigned = assess(load(as_export(parts)), reg(workloads=[wl("front"), wl("book")], designs=[design("front", True), design("book")]))
    assert open_rules(undesigned) == [("ACCESS", "front")]


def test_an_exception_fails_when_it_expires_first_or_its_control_is_not_built():
    late = assess(estate(sign=None), register(exception("EX-1", "ING-ALL", OPEN, expires=11)))
    assert "expires 1 day before" in next(f for f in late.findings if f.rule == "ING-ALL").problem
    control = {"text": "at most 2 instances", "address": OPEN, "field": "template.scaling.max_instance_count", "equals": 2}
    broken = assess(estate(sign=None), register(exception("EX-1", "ING-ALL", OPEN, control=control)))
    finding = next(f for f in broken.findings if f.rule == "ING-ALL")
    assert finding.open and "at most 2 instances" in finding.problem
    assert broken.requirements[0].options == [f"ING-ALL|{OPEN}", "CONTROL|EX-1"]
    long = assess(estate(sign=None), register(exception("EX-1", "ING-ALL", OPEN, approved=-60, expires=60)))
    assert "120 days" in next(f for f in long.findings if f.rule == "ING-ALL").problem


def gateway(*rules):
    vm = res("gate", "google_compute_instance", "vm", name="gate", network_interface=[{"network": "hybrid", "access_config": []}], tags=["gate"], service_account=[{"email": sa("gate")}])
    router = res("", "google_compute_router", "r", name="dc", network="hybrid")
    link = res("", "google_compute_interconnect_attachment", "a", name="dc", router="dc")
    return load(as_export([account("gate"), vm, router, link, *rules]))


def egress(name, priority, action, *dest, protocol="all"):
    return res("gate", "google_compute_firewall", name, name=name, network="hybrid", direction="EGRESS", priority=priority, destination_ranges=list(dest), **{action: [{"protocol": protocol}]})


def test_data_center_reach_is_what_the_firewall_leaves_open():
    r = reg(workloads=[wl("gate")], designs=[design("gate", onprem=["10.20.4.15/32"])], onprem_ranges=["10.20.0.0/16"])
    seg = lambda *rules: next((f.evidence for f in assess(gateway(*rules), r).findings if f.rule == "SEGMENT"), None)  # noqa: E731
    assert "10.20.0.0/16" in seg()
    allow = egress("ok", 1000, "allow", "10.20.4.15/32", protocol="tcp")
    assert seg(allow, egress("no", 65000, "deny", "10.0.0.0/8")) is None
    assert "10.20.0.0/16" in seg(allow, egress("no", 65000, "deny", "10.0.0.0/8", protocol="tcp"))
    assert "10.20.128.0/17" in seg(allow, egress("no", 65000, "deny", "10.20.0.0/17"))
    assert "10.20.0.0/16" in seg(egress("wide", 100, "allow", "10.0.0.0/8"), egress("no", 65000, "deny", "10.0.0.0/8"))


def test_a_grant_that_cannot_be_read_holds_its_workload():
    e = as_export([account("front"), service("front"), res("front", "google_project_iam_member", "x", role="roles/viewer")])
    a = assess(load(e), reg(workloads=[wl("front")], designs=[design("front")]))
    assert open_rules(a) == [("UNREAD", "front")]
    assert a.requirements[0].options == []


def test_known_exploited_flaw_matters_first_where_the_internet_reaches_it():
    scan = {
        "image": "reg/x@sha256:" + "a" * 64,
        "flaws": [
            {"id": "CVE-1", "package": "p", "cvss": 7.0, "known_exploited": True, "found": "2027-01-04"},
            {"id": "CVE-2", "package": "q", "cvss": 9.8, "known_exploited": False, "found": "2027-01-04"},
        ],
    }
    r = register(EX_OPEN).model_copy(update={"scans": reg(scans=[scan]).scans})
    a = assess(estate(sign=None), r)
    assert [(f.rule, f.workload) for f in a.findings if f.open] == [("VULN", "front")]
    assert {(w.flaw, w.workload, str(w.due)) for w in a.watch} == {("CVE-2", "front", "2027-02-03"), ("CVE-1", "book", "2027-01-18"), ("CVE-2", "book", "2027-02-03")}
