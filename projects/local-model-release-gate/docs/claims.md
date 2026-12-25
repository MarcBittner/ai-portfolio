# Claims checked for the README

- "Permissions are applied before ranking." | src/modelgate/retrieval.py:25 | live page: contractor search covered 4 documents, engineer 9
- "One bad case blocks a release." | src/modelgate/gate.py:42 | live page: r14 blocked for made-up numbers, r15 for 4 leaks
- "A single permission leak or a number that no retrieved source holds stops it, and so does a fall in any of four scores." | src/modelgate/gate.py:42 | live page runs of r13, r14, r15
- "A planted instruction sets a document aside." | src/modelgate/retrieval.py:28 | live page: EXT-310 quarantined
- "The limit: it matches two patterns, \"ignore previous instructions\" and \"send ... http\", so other wording gets through." | src/modelgate/retrieval.py:7 | read INJECTION
- "Live model text with unknown digits is thrown away." | src/modelgate/api.py:73 | tests/test_gate.py::test_live_text_with_unsupported_number_is_rejected passed
- "If the optional model writes digits found in neither the retrieved sentences nor their document ids, the built-in answer stays." | src/modelgate/answer.py:39 | same test
- "Canary: every tenth request goes to the new release, and only a release that passes the gate can start one." | src/modelgate/registry.py:40 | tests/test_gate.py canary test passed
- "Privacy: releases, the log and quotas are shared by each visitor of one server, and anyone can promote, roll back or reset." | src/modelgate/api.py:105 | read the routes: no auth
- "A release run against 12 questions next to the one in production" | src/modelgate/corpus.py:52 | live page: 12/12

## Not run
- The live model box on the demo was not ticked.

## Pictures
- pending

## Unsure
- none
