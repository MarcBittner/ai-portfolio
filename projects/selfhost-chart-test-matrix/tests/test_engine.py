import pytest

from chartmatrix import api, engine, issues, llm, render


def row(m, pid):
    return next(r for r in m["profiles"] if r["id"] == pid)


def failed(m, pid):
    return {f["check"] for f in row(m, pid)["failures"]}


def test_default_values_break_every_cluster_for_the_stated_reasons():
    m = engine.matrix()
    assert m["installs"] == 0
    assert failed(m, "aks") == {"api", "storage"}
    assert failed(m, "eks") == {"api", "ingress", "tls", "storage"}
    assert "requests" in failed(m, "autopilot")
    assert {"security", "ingress"} <= failed(m, "openshift")
    assert {"images", "security", "tls"} <= failed(m, "airgap")
    assert {"arch", "storage", "ingress"} <= failed(m, "k3s")


def test_suggested_values_pass_after_a_real_rerender():
    m = engine.matrix(fixed=True)
    assert m["installs"] == m["total"], [r["failures"] for r in m["profiles"]]
    assert row(m, "aks")["chart_changes"]


def test_pull_request_adds_failures_the_release_does_not_have():
    d = engine.pr_diff()
    assert d["verdict"] == "request changes"
    assert {"airgap", "autopilot", "openshift"} <= set(d["profiles_hit"])
    assert all("vault-log-shipper" in f["object"] for f in d["new_failures"])


def test_custom_values_clear_the_problem_they_target():
    r = engine.check_custom("eks", "ingress:\n  className: alb\n")
    assert "ingress" not in {f["check"] for f in r["failures"]}


@pytest.mark.parametrize("text", ["- a\n- b\n", "nonsense: 1\n", "a: &x 1\nb: *x\n", "ingress: 3\n", "ingress: [\n"])
def test_bad_values_are_refused(text):
    with pytest.raises(render.RenderError):
        engine.parse_overrides(text)


@pytest.mark.parametrize("issue", issues.ISSUES, ids=lambda i: i["id"])
def test_keyword_fallback_matches_labelled_issues(issue):
    c = llm.keyword_pick(f"{issue['title']}. {issue['body']}", api.candidates())
    assert (c["profile"], c["check"]) == issue["expect"]
