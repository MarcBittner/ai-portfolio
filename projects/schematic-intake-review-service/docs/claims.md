# Claims

- "Release | Bill of materials, refused with `409` while a finding is open" | src/schemreview/api.py:137 | pytest test_review_to_release got 409 before approvals
- "Paste or upload, up to 200 kB and 500 parts" | src/schemreview/netlist.py:7 | read the parser
- "Code re-checks a proposed change." | src/schemreview/physics.py:186 | pytest test_bad_model_answer_is_refused; verify() accepted ThetaJA 0, so the limit is stated
- "A proposal can change little." | src/schemreview/physics.py:150 | pytest refused a LoadCurrentA change
- "The design changes on approval." | src/schemreview/api.py:117 | pytest test_reject_changes_nothing_and_decides_once
- "A proposed change that fails the checks falls back to fixed rules." | src/schemreview/proposer.py:70 | pytest test_bad_model_answer_is_refused; live I2C fix came from the rules
- "A sample sensor board is loaded with five findings." | src/schemreview/sample.py:5 | live page showed Findings (5)
- "the database keeps the newest 200 designs" | src/schemreview/store.py:88 | pytest test_old_designs_are_pruned
- "a junction limit of 125 °C" | src/schemreview/physics.py:9 | live finding showed limit 125
- "Rail voltages are read from net names" | src/schemreview/physics.py:37 | renamed rails on the sample: only two I2C findings remained

## Not run

- Pasting your own netlist in Try it step 5 was not done on the live address; pytest covers accepted and rejected uploads.
- The other Try it steps were run on the live address on 2026-12-25.

## Pictures

pending

## Unsure

none
