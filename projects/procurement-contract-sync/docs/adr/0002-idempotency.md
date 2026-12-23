# 2. Every write can be repeated

A message is keyed by customer, source, order number and revision. The ERP write carries a key built from the same
values, so a retry after a lost reply returns the first document. The order is committed before the ERP is called.
Checked by `tests/test_api.py`.
