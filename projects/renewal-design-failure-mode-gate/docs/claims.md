# Claims

- "**A model review is compared with written rules.**" | src/gate/domain.py:111 | live walk: Ask the model first rejected an invented finding
- "A rule and line pair they did not find, or one it leaves out, rejects it." | src/gate/domain.py:128 | live walk of Bad proposals
- "The limit: the rules are keyword matches on single lines, and a repeated pair is not rejected." | src/gate/domain.py:126 | second reader input
- "**A rejected review gives way to the rules.**" | src/gate/engine.py:64 | live walk
- "The page then shows the review built from them." | src/gate/engine.py:64 | live walk
- "The limit: some malformed replies return an error, and the model's summary is not checked for truth." | src/gate/domain.py:131 | second reader inputs
- "**The verdict has to follow the findings.**" | src/gate/domain.py:130 | live walk: waved-through backfill rejected
- "A finding means the design goes back for changes." | src/gate/domain.py:91 | read verdict_of
- "The limit: a document that matches no rule gets no proposal, which does not prove it is safe." | src/gate/domain.py:96 | live walk of the safe design
- "**It works without a model.**" | src/gate/engine.py:41 | pytest test_no_gateway_is_labelled
- "**Run it** uses the rules alone." | src/gate/engine.py:45 | read run()
- "Four sample design documents" | src/gate/domain.py:41 | live walk
- "Under **Bad proposals**, press each of the five wrong reviews." | src/gate/domain.py:140 | live walk


## Not run

- All Try it steps were run on the live address.

## Pictures

- Pending.

## Unsure

- Nothing.
