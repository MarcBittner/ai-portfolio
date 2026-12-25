# Claims

- "Each interval carries its source file." | src/datakit/query.py:66 | live demo table and pytest test_download_holds_data_provenance_and_geojson
- "Code checks the model's reading of a request." | src/datakit/ask.py:35 | pytest test_a_wrong_model_answer_falls_back_to_rules
- "A prospect name from the model that is not on the list is not used." | src/datakit/ask.py:35 | ask() with a stubbed prospect "Nowhere" answered from the built-in rules
- "The limit: a wrong element, another real prospect or a typed number in the wrong field can pass." | src/datakit/ask.py:45 | stubbed replies with element co, prospect Mill Creek, and min_pct 200 were accepted
- "One filter serves screen, download and JSON." | src/datakit/views.py:84 | read views.datakit and query.clean
- "The limit: the table and the JSON list only the first 25 intervals, while the download holds the full set." | src/datakit/query.py:61 | read summary() and bundle()
- "It reads "37 of 41 rows loaded, 4 held" and shows how each column and unit was converted." | web/src/Files.tsx:47 | live demo
- "Under Held for a person, in row 13 change the hole field to KD019 and press Apply fix." | src/datakit/seed.py:49 | live demo: row 13 held, then loaded
- "It now reads 38 loaded, 3 held." | web/src/Files.tsx:47 | live demo: "38 of 41 rows loaded, 3 held"
- "The sample sentence fills the filter: copper, grade 1, North Ridge, down to 200 m." | web/src/DataSets.tsx:16 | live demo: fields read cu, 1, North Ridge, 200
- "Ranked search over 14 field notes" | src/datakit/seed.py:58 | counted NOTES
- "It returns up to five notes as written." | src/datakit/notes.py:17 | live demo showed five
- "Model: set LLM_GATEWAY_URL to use one." | src/datakit/ask.py:76 | read ask()

## Not run

- The live-demo steps listed below were done by the earlier session of this batch. The session that finished the batch could not reach the live address (its network refuses the host).
- All five Try it steps were done on the live demo.
- The Dockerfile was not built. No model gateway was run locally.

## Pictures

Pending: a script adds docs/main.webp and docs/after.webp.

## Unsure

None.
