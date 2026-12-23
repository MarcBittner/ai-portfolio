# 3. The database separates customers

Each request runs as a role without rights to skip row-level security, with the customer set for that transaction.
A query with a missing filter returns nothing extra. Checked by `tests/test_architecture.py` and `tests/test_api.py`.
