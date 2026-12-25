# Claims

- "The model has no vote." | src/searchgate/gate.py:72 | review() takes no model input; live page showed the gate's BLOCK beside a rejected draft
- "A change cannot edit its own gate." | src/searchgate/gate.py:81 | a patch with max_class_ndcg_drop returned BLOCK
- "A model review is checked before it is shown." | src/searchgate/agent.py:39 | fake replies with q01 was rejected; "forty percent" and "should ship" passed (the stated limit)
- "A model patch is measured, not trusted." | src/searchgate/agent.py:99 | fake out-of-range and gate-editing patches; the rule fix followed
- "Data: 160 products and 36 queries in four classes." | src/searchgate/data.py:52 | the live self-test printed 160 products and 36 queries

## Not run

Every Try it step was run on the live address with a headless browser; the live model's answer varies. The commands under Run it were run from a copy of the folder.

## Pictures

Pending.

## Unsure

Nothing kept.
