# Claims checked for the README

- "An open question is planned at its largest answer." | src/delivery_bench/catalog.py:72 | pytest test_open_question_is_planned_at_the_largest_answer passed
- "Requirements come from fixed rules, not from a model." | src/delivery_bench/catalog.py:57 | drafted "We do not need billing." (billing created) and "Add earthquake cover." (nothing created) on a local server
- "One person gets at most 20 hours a week on one requirement." | src/delivery_bench/planner.py:30 | pytest planner test passed; read the loop
- "Product work moves only when the move box is ticked." | src/delivery_bench/service.py:122 | fitted and committed plans that were late, both accepted with 200
- "Writes take one database lock, so two commits do not book the same free hour." | src/delivery_bench/db.py:22 | three commits sent at once: no new over-capacity week compared with the sample
- "Tick **Move product feature work out of the way** and fit again: 1 week late, at a cost of 117 hours of product work." | src/delivery_bench/service.py:157 | ran the steps on the live demo and on a local server: 117 hours
- "Press **Commit to bench**, choose Prairie Farm Mutual and press **Fit to bench**: 2 weeks late." | src/delivery_bench/service.py:182 | same walk

## Not run

- `.venv/bin/uvicorn` on port 8080 with the sample database address: run on port 8071 against a local PostgreSQL 16 with trust login.
- The Dockerfile was not built.

## Pictures

pending

## Unsure

nothing
