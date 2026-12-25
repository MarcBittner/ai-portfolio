# Claims checked for the README

- "Code, not a model, judges the draft." | src/citecheck/check.py:47 | judged the role-swapped sentence below: it passed
- "A tenant must give a landlord at least 60 days" | src/citecheck/check.py:76 | judge() on the full sentence returned supported
- "A repealed section is left out of the search behind a draft and flagged if cited." | src/citecheck/search.py:91 | pressed Check citations after ingest on the live demo: replaced section flagged; the evaluation's other search modes still return repealed law
- "A filing with no date line, or many damaged words, is held for review." | src/citecheck/ingest.py:59 | pressed Ingest on the live demo: two held for review
- "With no model set, the draft quotes up to two of the passages found." | src/citecheck/draft.py:45 | pressed Draft answer on a local server with no model
- "Figures are compared with the source and its citation name." | src/citecheck/check.py:74 | judge() passed "fifteen days" and "two hundred months"
- "a passage quoted word for word can be flagged." | src/citecheck/check.py:82 | the two-sentence deposit passage, quoted whole, was flagged on 'not'
- "two of four reversed meanings pass." | src/citecheck/evals.py:49 | Run evaluation showed 2 of 4 caught

## Not run

- The model path on a local server: the live demo showed a model draft; its wording was not compared.
- `.venv/bin/python -m citecheck` on port 8080: run on another port with PORT set.

## Pictures

pending

## Unsure

nothing
