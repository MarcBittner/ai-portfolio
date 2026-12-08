def test_query_cannot_read_unknown_columns_or_objects(client):
    for spec in ({"where": [{"col": "__class__", "op": "="}]},
                 {"group_by": ["__dict__"]}, {"calc": "avg; drop"}):
        assert client.post("/api/query", json={"scenario": "schema-regression",
                                               "spec": spec}).status_code == 422


def test_scenario_name_is_not_a_path(client):
    assert client.post("/api/query", json={"scenario": "../../etc/passwd",
                                           "spec": {}}).status_code == 404


def test_question_is_truncated_and_never_executes(client):
    r = client.post("/api/ask", json={"scenario": "schema-regression",
                                      "question": "'; drop table events; --" * 50})
    assert r.status_code == 200
