from awslab import data, workflow


def test_prototype_stops_at_first_malformed_report():
    r = workflow.run("prototype")
    assert r["stopped_at"]["id"] == "R017" and r["stored"] == 17 and r["total"] == data.N


def test_production_processes_everything_but_poison():
    r = workflow.run("production")
    assert r["stored"] == data.N - len(data.MALFORMED)
    assert r["retried"] == len(data.TRANSIENT)
    assert r["dead_lettered"] == len(data.MALFORMED)
    assert r["stored"] + r["dead_lettered"] == data.N


def test_sql_counts_match_stored_rows():
    r = workflow.run("production")
    assert sum(s["count"] for s in r["act_now_by_site"]) == r["act_now"] > 0


def test_score_rules():
    assert workflow.score("Flooding at the cable vault") == 5
    assert workflow.score("Routine check complete") == 0
