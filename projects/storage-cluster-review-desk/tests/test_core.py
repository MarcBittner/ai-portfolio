from clusterreview import data, export, llm, report, review


def test_trend_warns_before_the_threshold_fires():
    f = review.forecast("eu-central-003", "put_p99_ms")
    assert f["status"] == "developing" and f["now"] < f["limit"] and 0 < f["days_to_limit"] < 10


def test_flat_cluster_is_quiet():
    assert all(review.forecast("us-west-001", m)["status"] == "steady" for m in data.METRICS)


def test_disk_growth_is_judged_against_hardware_lead_time():
    f = review.forecast("us-west-002", "disk_used")
    assert f["status"] == "developing" and f["days_to_limit"] < review.HARDWARE_LEAD_DAYS
    assert "hardware order" in review.escalation(f)


def test_sla_states():
    states = {s["cluster"]: s["state"] for s in review.sla()}
    assert states["us-west-004"] == "at risk"
    assert states["us-west-001"] == "within"


def test_only_repeated_causes_get_plans():
    causes = [p["cause"] for p in review.action_plans()]
    assert causes[0] == "IPVS connection table full" and "Certificate renewal missed" not in causes


def test_patching_never_drains_below_serving_floor():
    for n in (1, 4, 64):
        for r in review.patch_plan(n)["rows"]:
            c = next(c for c in data.CLUSTERS if c.name == r["cluster"])
            assert c.hosts - c.unhealthy - r["wave"] >= c.min_serving


def test_a_bigger_wave_meets_the_deadlines():
    best = review.smallest_passing_wave()
    assert best and best > 4
    assert review.patch_plan(4)["missed"] > 0 == review.patch_plan(best)["missed"]
    assert review.patch_plan(best - 1)["missed"] > 0


def test_report_check_rejects_invented_figures_and_clusters():
    known = report.facts(4)
    act = known[1].split(": ")[1].rstrip(".")
    assert report.check(f"Action is needed on {act}.", known) == []
    assert report.check(f"Action is needed on {act}; 4321 customers hit.", known)
    assert report.check(f"Action is needed on {act} and ap-south-009.", known)
    assert report.check("All is well.", known)


def test_rejected_model_draft_falls_back(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply("Downtime fell 87%.", "free", "model"))
    out = report.build(4, use_model=True)
    assert out["rejected_draft"] and "87" not in out["summary"]


def test_exports_parse():
    assert 'cluster_disk_used{cluster="us-west-002"} 79.4' in export.metrics()
    assert "predict_linear(cluster_put_p99_ms[14d]" in export.alert_rules()
    assert len(export.dashboard()["panels"]) == len(data.METRICS)


def test_report_check_rejects_claims_the_facts_contradict():
    known = report.facts(64)
    bad = "us-west-004 needs action. Patches at us-east-005 are missing deadlines. Disk use on us-west-002 is exceeding limits."
    assert len(report.check(bad, known)) == 2
    good = "us-west-004 needs action and has exceeded its latency limit. No patch deadlines are missed."
    assert report.check(good, known) == []
