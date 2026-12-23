# 1. One order format, connectors as data

Every source is translated to `connectors/canonical.py`. A connector is a table of field paths; a customer's custom
fields override entries in that table. Connectors may not import anything that reads or writes data.
Checked by `tests/test_architecture.py`.
