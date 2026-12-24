# Claims

- "A step reads its own fields." | src/handoff/runner.py:24 | pytest tests/test_handoff.py::test_out_of_scope_field_is_refused; walked "Agent asks for salary"
- "hours returned counts agent steps in full and drafted steps at 0.7" | src/handoff/store.py:9 | pytest tests/test_handoff.py::test_ranking_covers_each_workflow; read the query
