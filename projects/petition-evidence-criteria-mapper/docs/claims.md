# Claims

- "A quote must be word for word from its document." | src/gate/domain.py:106 | live page: invented quote rejected
- "A passage that is not in the text fails." | src/gate/domain.py:106 | same
- "The check does not judge length, so a very short fragment passes." | src/gate/domain.py:106 | code read of the substring test
- "The answer key is written by hand." | src/gate/domain.py:29 | code read of the case definitions
- "A model mapping is accepted only if it maps the labelled documents to their labels, so this works on these four cases, not on new files." | src/gate/domain.py:110 | live page: model answer rejected
- "The count is of different criteria." | src/gate/domain.py:74 | live page duplicate-awards showed 2 of 3
- "Code computes it from the labels, with three as the bar." | src/gate/domain.py:15 | code read
- "A failed answer is not used." | src/gate/engine.py:58 | live page showed the deterministic answer after a rejection
- "Four invented clients with their documents" | src/gate/domain.py:39 | live page
- "Five wrong answers written by hand" | src/gate/domain.py:130 | live page, all five rejected
- "Past 200 runs, new ones share an id and overwrite each other." | src/gate/api.py:60 | code read
- "nine rows: four cases and five wrong proposals." | src/gate/evaluate.py:12 | python -m gate.evaluate printed 9/9

## Not run

- none of the Try it steps were skipped; all were run on the live address.

## Pictures

- pending

## Unsure

- none
