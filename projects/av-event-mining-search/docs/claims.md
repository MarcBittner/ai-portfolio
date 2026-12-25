# Claims and how each was checked

- "The 1,500 clips are invented text descriptions, not video." | src/avmine/corpus.py:42 | read the code; pytest
- "The bm25 rows shown all say wildlife, while the vector list also finds deer and stray dog clips." | src/avmine/search.py:106 | live page and local /compare
- "The lists now hold clips labelled as snow." | src/avmine/search.py:121 | live page with weather snow
- "Press **Show the eval**. Mean recall at 20 is 0.332 for bm25, 0.887 for vector and 0.773 for hybrid, and three checks pass." | src/avmine/evaluate.py:11 | live page
- "Rankers are measured, not assumed." | src/avmine/evaluate.py:11 | pytest (12 passed)
- "A dataset id follows from its record." | src/avmine/api.py:61 | pytest test_curate_manifest_is_stable_and_stamped
- "Some bad settings are refused." | src/avmine/api.py:33 | pytest test_bad_input_is_422; /compare with mode "nope": 200
- "Limit: an empty one means no filter, and the compare request ignores the ranker name." | src/avmine/api.py:57 | local POSTs: 200
- "Hybrid must beat bm25 by at least 0.2 and reach 0.7, and each query needs at least 3 relevant clips." | src/avmine/evaluate.py:25 | read the code
- "The clips are generated from a fixed seed when the app starts, so the same code builds the same library." | src/avmine/corpus.py:56 | pytest test_corpus_is_deterministic
- "**Fusion:** reciprocal ranks with k 60, taken from the top 100 of each ranker, with the vector side weighted 2. The weather filter is applied afterwards." | src/avmine/search.py:111 | read the code
- "**Recall:** the relevant clips found, divided by 20 or by the number of relevant clips, whichever is smaller." | src/avmine/evaluate.py:22 | read the code

## Not run

- "live page" results in this file come from the earlier session of this batch. In the later session the network refused the live address; a second reader checked the Try it steps on a local server, run over HTTP, without clicking the page.
- All Try it steps were run on the live address. The uvicorn command and the Dockerfile were not run. venv, install and pytest were run on a copy.

## Pictures

- Pending. A script adds docs/main.webp and docs/after.webp.

## Unsure

- Nothing kept that could not be tried or read in the code.
