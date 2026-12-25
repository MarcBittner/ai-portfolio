# Claims

- "Promotion needs a passing report." | src/feature_platform/engine.py:142 | live page: v3 Promote refused (403)
- "A candidate is checked theme by theme." | src/feature_platform/engine.py:78 | live page and lfp-gate v3: accuracy 0.83 passes the floor, manager recall 0 blocks
- "A live answer with no theme word is not used." | src/feature_platform/engine.py:55 | parse_label("This is not about pay, it is manager") gave pay; "banana" gave None
- "A spent budget stops new calls." | src/feature_platform/engine.py:171 | live page: orchid-health refused with 429; its use showed 100.5%
- "Two customers reach their budget and their later calls are refused." | src/feature_platform/data.py:39 | live page after replay: delta-retail 100%, orchid-health 100.5%, pine-logistics 15.8%

- "Tests a version on 30 labelled comments and compares a candidate with production" | src/feature_platform/data.py:1 | live gate report: 30 labelled comments
- "The limit: 30 comments is a small set, and v2 scores full marks on it." | src/feature_platform/data.py:1 | live v2 report: accuracy 1.00 on 30

## Not run
None of the Try it steps. They were pressed on the live address with headless Chromium. No model gateway was run locally.

## Pictures
pending

## Unsure
None.
