# Claims

- "A difference counts as explained only when its causes add up." | src/cutdesk/engine.py:108 | pytest includes a changed old figure giving "unexplained"
- "Revenue stays with the region held on the order date." | src/cutdesk/model.py:33 | live run: west and central differences named the region move
- "Approval is refused while a blocker is open." | src/cutdesk/engine.py:175 | pytest: approve returns 409 before sign-off
- "In the desk, an unclassified column is masked for each role." | src/cutdesk/model.py:65 | live page: tax_id read *** before it was classified
- "Fourteen raw order rows end as ten clean ones, two orders are listed with the rule they failed, and six revenue figures need sign-off." | src/cutdesk/data.py:14 | live run of the pipeline
- "the grant covers the whole schema" | src/cutdesk/bundle.py:107 | read governance.sql on the live page: GRANT SELECT ON SCHEMA

## Not run

- `pip install` was run as `uv pip install ".[dev]"` in Python 3.12.

## Pictures

Pending.

## Unsure

None.
