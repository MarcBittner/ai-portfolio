"""The hard rule: a setting is called broken only when the two running copies answer differently."""

import pytest

from movecheck.check import SERVICES, check

EXPECTED = {
    "loan-docs": {"upload-limit": "large-upload", "preview-folder": "preview", "scan-queue": "scan"},
    "payoff-quote": {"database": "quote", "time-zone": "payoff-date", "frame-header": "quote-page"},
    "rate-import": {"nightly-job": "night", "archive-folder": "rate-sheet", "alert-topic": "alert"},
}


def request(report, key):
    return next(r for r in report["requests"] if r["id"] == key)


@pytest.mark.parametrize("service", sorted(EXPECTED))
def test_a_straight_move_breaks_three_requests(service):
    report = check(service)
    broken = {r["id"] for r in report["requests"] if r["differs"]}
    expected = set(EXPECTED[service].values())
    if service == "payoff-quote":
        expected.add("health")
    assert broken == expected
    assert report["breaks"] == 3
    assert report["verdict"] == "Not ready: 3 things would break"


@pytest.mark.parametrize("service,fix", [(s, f) for s, fixes in EXPECTED.items() for f in fixes])
def test_one_fix_passes_its_request_and_carries_its_line(service, fix):
    report = check(service, fixes=[fix])
    assert not request(report, EXPECTED[service][fix])["differs"]
    assert report["breaks"] == 2
    rows = [row for row in report["rows"] if row["fix"] == fix]
    assert rows and {row["status"] for row in rows} == {"carried"}
    assert all(row["became"] for row in rows)


@pytest.mark.parametrize("service", sorted(EXPECTED))
def test_all_fixes_make_the_move_ready(service):
    report = check(service, fixes=list(EXPECTED[service]))
    assert report["breaks"] == 0, [r for r in report["requests"] if r["differs"]]
    assert report["verdict"] == "Ready: every request was answered the same"


def test_the_requests_really_reach_both_copies():
    large = request(check("loan-docs"), "large-upload")
    assert large["beanstalk"]["status"] == 201 and large["eks"]["status"] == 413
    assert large["beanstalk"]["body"]["bytes"] == 12 * 1024 * 1024
    assert "12 MB closing document is refused" in large["line"]


def test_a_redirecting_health_path_is_judged_differently():
    report = check("loan-docs", changes=["health-redirect"])
    health = request(report, "health")
    assert health["beanstalk"]["status"] == health["eks"]["status"] == 302
    assert health["beanstalk"]["healthy"] is False and health["eks"]["healthy"] is True
    assert health["differs"] and report["breaks"] == 4


def test_a_double_underscore_property_is_read_by_both_copies():
    info = request(check("loan-docs", changes=["new-property"]), "info")
    for side in ("beanstalk", "eks"):
        assert info[side]["body"]["banner"] == "Closing-week hours"
    assert not info["differs"]


def test_more_instances_and_a_bigger_upload_limit_reach_the_files():
    report = check("loan-docs", changes=["min-instances"])
    assert "minReplicas: 4" in report["files"]["k8s/hpa.yaml"]
    report = check("loan-docs", changes=["upload-50"], fixes=["upload-limit"])
    assert "nginx.org/client-max-body-size: 50M" in report["files"]["k8s/ingress.yaml"]


def test_the_report_names_the_line_the_visitor_changed():
    report = check("loan-docs", changes=["min-instances"])
    assert [r["name"] for r in report["rows"] if r["id"] in report["edited"]] == ["MinSize"]
    assert check("loan-docs")["edited"] == []


@pytest.mark.parametrize("service", sorted(SERVICES))
def test_a_broken_file_stops_the_check_and_names_the_line(service):
    report = check(service, changes=["bad-indent"])
    assert report["error"]["file"].startswith(".ebextensions/")
    assert report["error"]["line"] > 0
    assert report["files"] == {} and report["requests"] == []
    assert report["verdict"].startswith("Not checked")


@pytest.mark.parametrize("bad", [{"service": "nope"}, {"fixes": ["nope"]}, {"changes": ["nope"]}])
def test_only_listed_choices_are_accepted(bad):
    with pytest.raises(ValueError):
        check(**{"service": "loan-docs", **bad})
