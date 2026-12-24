# Claims

Run on a local copy, Python 3.11. pytest: 6 passed.

- "Your judgment comes first." | src/floorplan_review/static/index.html:63 | app: Show automated check results with empty ratings gave a message, Submit review with unmarked results too
- "Someone who calls the API directly can read the key with an empty review." | src/floorplan_review/api.py:89 | POST /api/tasks/accessible-suite/review with an empty triage returned the key
- "Some warnings are wrong on purpose." | src/floorplan_review/checks.py:3 | pytest, test_windowless_bathroom_is_a_false_alarm
- "In the barrier-free suite the key calls four of nine results false alarms." | src/floorplan_review/review.py:14 | counted in the table after Submit review
- "The checks read the drawing file." | src/floorplan_review/review.py:27 | pytest, test_dxf_round_trip_keeps_geometry and test_uploaded_dxf_is_checked_and_junk_is_refused
- "Limit: a room is read as the rectangle around its outline, so an L-shaped room counts as a full one." | src/floorplan_review/drawing.py:46 | uploaded a copy with a thin L-shaped living room: no new result
- "An edited drawing gets its own result." | src/floorplan_review/api.py:112 | uploaded the edited copy below
- "With the barrier-free prompt chosen, make the living room 1,000 mm wide and it is flagged as too narrow for a wheelchair to turn." | src/floorplan_review/checks.py:60 | uploaded solution A with the living room outline cut to 1,000 mm: "1000 mm across; a 1500 mm turning circle does not fit"
- "Circles on those layers without that data are refused. Other shapes there, such as arcs, are accepted and ignored." | src/floorplan_review/drawing.py:51 | uploaded a copy with the extra data of one door removed: 422, not a readable review DXF
- "Two jobs: a barrier-free suite and a two-bedroom laneway house" | src/floorplan_review/tasks.py:46 | counted in the list

## Not run

- The live address: this network refuses it. The Try it steps were done in a browser on a local copy.

## Pictures

- Pending: `docs/main.webp` (first prompt) and `docs/after.webp` (after Submit review).

## Unsure

- Nothing left.
