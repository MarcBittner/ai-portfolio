# Claims checked for the README

- "A carrier is described by one configuration entry." | src/cfp/data.py:8 | pressed northwind on the live demo and read the entry; pipeline.py:113 reads the history for the feed
- "The file is checked before it is loaded." | src/cfp/pipeline.py:87 | ran the three 20261216 files on the live demo: 0 rows loaded each
- "A load far below the recent average is flagged, not stopped." | src/cfp/observe.py:23 | ran northwind_elig_20261217.txt: 12 loaded, volume-drop fired, relationships test failed for 150 rows
- "Model tests run after each load." | src/cfp/pipeline.py:104 | ran summit_claims_20261215.csv: warning, 240 loaded, summary table showed 3 no_member
- "No language model is called." | src/cfp/llm.py:11 | pressed Classify: the page names a deterministic stand-in; read llm.py
- "Press **Classify** on `partner_drop_8841.dat` to see it read as claims with confidence 0.86." | src/cfp/llm.py:20 | pressed it on the live demo
- "Limit: the 12-row file still replaces that carrier's roster." | src/cfp/pipeline.py:98 | ran northwind_elig_20261217.txt: 12 rows loaded in place of the 50

## Not run

- `.venv/bin/uvicorn` on port 8080: the Try it steps were run on the live demo instead. The install and the tests were run in a copy of the folder.

## Pictures

pending

## Unsure

nothing
