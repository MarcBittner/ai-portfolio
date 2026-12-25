# Claims, for the reviewer

Everything was run on a local copy with Python 3.11, because this session's network blocks the live address. "Browser" means Chromium against that local copy.

- "A line that is not understood becomes an open item." | src/deploy_kit/standards.py:101 | Added "Floor finish: epoxy" to a customer's standards: held, with that line as the open item.
- "Without the power redundancy line the app assumes 2N and can still deliver." | src/deploy_kit/pipeline.py:25 | Removed the line from the colocation customer and regenerated the model: delivered, no open items, power redundancy 2N.
- "Eleven rules read the standards, and a rule has to match the whole line." | src/deploy_kit/standards.py:72 | Counted the list. The page says 11 parameters set.
- "An open item holds the package." | src/deploy_kit/pipeline.py:57 | Browser: held in steps 1, 2, 4 and 5, delivered in step 3 with none left.
- "Layers without a rule, counts that differ from the model, and document numbers in the wrong format all count." | src/deploy_kit/pipeline.py:18 | Browser for layers and counts. For numbers: changed the pattern of the colocation customer, and the five documents became five open items, held.
- "Generators are sized but not compared." | src/deploy_kit/connectors.py:16 | Read: reconcile loops over cooling units and UPS modules.
- "An unsupported standard blocks delivery." | src/deploy_kit/standards.py:109 | Browser step 4: held, with layers and counts clean. test_engine_gap_never_delivers passes.
- "Limit: the page still shows sizes for that customer, worked out with a stand-in value." | src/deploy_kit/pipeline.py:25 | Browser step 4: 4 / 8 UPS modules, worked out as 2N.
- "Open items use the customer's field names." | src/deploy_kit/connectors.py:39 | Browser steps 1 and 5: ref, title, owner, due, severity against id, subject, assignee, needed_by, priority.
- "The field names come from the sample settings, not from the standards document." | src/deploy_kit/pipeline.py:56 | Read: the names are the pm_fields list. The tracker line of the document is kept as text.
- "The package is held with three open items: a drawing layer without a rule, one cooling unit too few (22 of 23) and two UPS modules too few (26 of 28)." | src/deploy_kit/connectors.py:20 | Browser step 1.

## Not run

- The Try it steps on the live address: this session's network refuses it. The same steps were done in a browser on the local copy, and the results in the README come from there.

## Pictures

- `docs/main.webp`: pending. Screen to take: step 1, from the banner to the open items.
- `docs/after.webp`: pending. Screen to take: step 4, with the held banner, the stages and the open item.

## Unsure

- None.
