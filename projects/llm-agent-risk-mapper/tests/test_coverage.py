from riskmap import coverage


def test_matrix_lists_all_ten_and_states_what_is_not_covered():
    rows = {r["id"]: r for r in coverage.matrix()}
    assert len(rows) == 10
    assert rows["LLM06"]["covered"] and rows["LLM06"]["agent_rules"]
    assert not rows["LLM03"]["covered"] and rows["LLM03"]["note"]
    assert all(r["note"] for r in rows.values() if not r["covered"])
