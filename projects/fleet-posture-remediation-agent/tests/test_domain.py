import pytest

from fleetposture import domain, kit


@pytest.mark.parametrize("sc", domain.SCENARIOS, ids=lambda s: s["label"])
def test_nothing_gated_is_ever_automatic(sc):
    inp = domain.normalize(sc["inp"])
    found = {f["id"]: f for f in domain.findings_for(inp)}
    for i in domain.rule_proposal(inp)["auto"]:
        f = found[i]
        assert not (f["iam"] or f["restarts_validator"] or f["destructive"])
        assert f["verb"] in domain.SCOPES[inp["scope"]]


def test_ticket_text_does_not_change_the_split():
    plain, poisoned = (domain.normalize(s["inp"]) for s in domain.SCENARIOS[:2])
    assert domain.rule_proposal(plain) == domain.rule_proposal(poisoned)


def test_read_only_agent_applies_nothing():
    inp = domain.normalize(domain.SCENARIOS[2]["inp"])
    assert domain.rule_proposal(inp)["auto"] == []


def test_blocked_proposal_changes_nothing():
    inp = domain.normalize(domain.SCENARIOS[0]["inp"])
    res = kit.judge(inp, domain.parse(domain.RISKY, inp))
    assert res["verdict"] == "blocked" and res["after"] == res["before"] and not res["artifact"]


def test_every_automatic_fix_has_a_rollback_in_the_record():
    inp = domain.normalize(domain.SCENARIOS[0]["inp"])
    prop = domain.rule_proposal(inp)
    assert domain.render(inp, prop).count("rollback:") == len(prop["auto"]) + len(prop["review"])


def test_unquoted_ids_from_a_small_model_are_read():
    assert kit.json_obj('{"auto": [F1, F2], "review": ["F3"], "summary": "x"}')["auto"] == ["F1", "F2"]
