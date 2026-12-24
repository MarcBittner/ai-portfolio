# Claims

- "1,620 mappings" | src/convdesk/estate.py SIZE | tests/test_desk.py::test_inventory_counts_every_mapping
- "a subquery or a file read is refused before anything runs" | src/convdesk/convert.py check_draft | tests/test_desk.py::test_draft_refuses_other_sql
- "nothing you type is stored on the server" | src/convdesk/api.py | no write, database or log of request bodies in the module
- "each listed rule is shown to be needed" | tests/test_desk.py::test_each_listed_rule_is_needed | pytest
