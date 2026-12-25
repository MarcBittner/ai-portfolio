# Claims

- "The causes come from tagged records, not from a model." | src/iei/pipeline.py:102 | Ran the three incidents with no model: cards appeared.
- "A model draft is checked before it replaces the plain statement." | src/iei/pipeline.py:152 | Stub drafts: one citing its card's record was kept, three citing another record were rejected.
- "It must cite records retrieved for that card and avoid a list of blame words, and its figures are compared with the cited records." | src/iei/gate.py:8 | Regression set traps and test_model_statements_are_gated.
- "Limit: the check skips text written like a record id, such as T-45, a figure written in words passes, and truth is not tested." | src/iei/gate.py:5 | gate.check accepted a draft with "forty five minutes"; a reader passed "T-45 minutes".
- "In INC-214, the graph brings in an old report that word search misses." | src/iei/retrieval.py:76 | Regression set: H-031 missed by keyword, vector and hybrid, found by hybrid+graph.
- "In the other two incidents, keyword search finds the earlier report too." | src/iei/retrieval.py:31 | Ran INC-221 and INC-230 in keyword mode: H-044 and H-052 shown as repeats.
- "The server refuses a review unless each card is accepted or rejected." | src/iei/api.py:95 | test_partial_review_is_refused: 422.
- "Some broken replies, such as an empty list of choices or a response shorter than its declared length, fail the whole run." | src/iei/llm.py:21 | Stub replied {"choices":[]}: run state failed, IndexError.
- "It leaves out the review step, and lists a graph query even in modes that make none" | src/iei/pipeline.py:79 | a reader ran all four modes and reviewed: no review step in the trace, graph_query listed in each mode

## Not run

- All Try it steps on the live address: this network refuses the host. Run on a local server with a headless browser.
- A real model gateway: a local stub stood in.

## Pictures

Pending. A script adds them.

## Unsure

None.
