# Claims

- "A held batch cannot be exported." | src/oncoqc/api.py:87 | pytest; live app: exports unlocked only after RELEASE
- "It is held while a diagnosis, stage or biomarker discrepancy is unreviewed." | src/oncoqc/extractor.py:18 | live app: HOLD with 28 open, RELEASE after review
- "ECOG and first therapy mismatches do not hold it, and can be exported unreviewed." | src/oncoqc/qc.py:228 | live app: RELEASE with 17 discrepancies still open
- "Missed and wrong values are counted apart." | src/oncoqc/qc.py:30 | live table: stage 60% recall, 92% accuracy
- "Extracted values point back to the page." | src/oncoqc/extractor.py:22 | live app highlighted the source line
- "A value taken from the reference by a reviewer carries none." | src/oncoqc/qc.py:228 | read: source cleared for extractor_wrong
- "A fix is compared value by value." | src/oncoqc/qc.py:195 | live compare: six critical values broken
- "Under the discrepancies, select patient P-12009, field HER2 status." | src/oncoqc/synth.py:1 | live app showed the row
- "The extractor said Positive." | src/oncoqc/extractor.py:62 | live app, P-12009 HER2
- "The highlighted line says 2+ with FISH not amplified, which is negative." | src/oncoqc/synth.py:1 | live app source view
- "It gives accuracy with 95% intervals, the drift against July to September and the limitations." | src/oncoqc/qc.py:276 | live report
- "Compares two rule sets value by value on all six batches" | src/oncoqc/synth.py:6 | live compare
- "A seeded generator makes 40 patients a month for six months, with the reference values." | src/oncoqc/synth.py:9 | read the constants
- "A field alarms when the latest month is more than 5 points under its baseline and the top of its interval is under it too." | src/oncoqc/qc.py:153 | read the condition

## Not run
- `pip install -e '.[dev]'` was run as installs into a fresh environment, with tests from the source folder.
- The Try it steps were done on the live address.

## Pictures
pending

## Unsure
none
