from psrw import evaluation, triage


def run():
    reps = [{k: v for k, v in r.items() if k != "gold"} for r in evaluation.SET["reports"]]
    t = triage.triage(reps)
    return {r["id"]: r for r in t["results"]}, t


def test_computed_severity_overrides_reporter_claim():
    by, _ = run()
    assert by["R10"]["claimed"] == "low" and by["R10"]["band"] == "low"
    assert by["R03"]["claimed"] == "high" and by["R03"]["band"] == "critical"
    assert any("reaches other customers" in w for w in by["R03"]["why"])


def test_duplicates_in_batch_and_against_known_issues():
    by, _ = run()
    assert by["R04"]["duplicate_of"] == "R01"
    assert by["R08"]["duplicate_of"] == "K-103"
    assert by["R01"]["status"] == "fix_now"


def test_thin_report_needs_info():
    by, _ = run()
    assert by["R15"]["status"] == "needs_info"


def test_systemic_class_needs_three_reports_and_two_services():
    _, t = run()
    sys = {s["cls"]: s for s in t["systemic"]}
    assert set(sys["bola"]["reports"]) == {"R01", "R02", "R17"}
    assert len(sys["bola"]["services"]) == 3
    assert "require_object_access" in sys["bola"]["fix"]
    assert "ssrf" not in sys


def test_endpoint_normalisation():
    assert triage.endpoint("GET /api/v2/bookings/8841?x=1") == "/api/v2/bookings/{id}"


def test_narration_check():
    _, t = run()
    assert triage.verify_narration("Object access is the pattern in [R01] and [R02].", t)[0]
    assert not triage.verify_narration("See [R06].", t)[0]
