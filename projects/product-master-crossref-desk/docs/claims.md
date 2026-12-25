# Claims

Probes ran on a copy of the project in a scratch folder (Python 3.13, the packages in pyproject.toml).

- "A pair of rows merges on its own only with a shared valid UPC, or a shared maker and part number." | src/prodmaster/core.py:67 | compare() over the sample rows and core.build on a fresh state: scores of 0.9 and up come only from those two returns; 0 wrong merges; look-alikes sat in the queue
- "Two blank part numbers from one maker count as shared." | src/prodmaster/core.py:30 | core.compare on two made-up rows from one maker with blank part numbers and no UPC gave 0.95
- "A difference in size or material keeps that pair from merging on its own." | src/prodmaster/core.py:34 | compare() on BW-BV075F/AQ-7782 (same UPC, 3/4 in vs 1 in) gave 0.65, under 0.9
- "This compares two rows at a time, so a third row that matches both can still join them." | src/prodmaster/core.py:65 | made-up rows: 3/4 in and 1 in plus a third with no size; core.clusters put all three in one item
- "A size the parser does not read is not compared." | src/prodmaster/core.py:27 | made-up rows "BALL VALVE 3/4 BRS" and "1 BRASS BALL VLV" with one UPC merged
- "A suggestion changes no item until a category is accepted." | src/prodmaster/api.py:87 | POST /api/suggest with no endpoint and with a fake one: item fields, categories and counters unchanged apart from the stored suggestion
- "Model and keyword guess only propose." | src/prodmaster/api.py:87 | same runs
- "The list comes preset to the proposal, so read it before you accept." | src/prodmaster/static/index.html:93 | browser run: after Suggest with AI the list showed the proposed category
- "A model attribute is kept only if its text is in a source description." | src/prodmaster/ai.py:75 | live demo run dropped material 'brass' (the source says BRS); tests/test_core.py drops Titanium
- "For size, a plain number passes, so "25" taken from "25-75" would become 25 in." | src/prodmaster/ai.py:79 | ai.guard with size "25" on "PRV 3/4 BRS FIP 25-75 ADJ" kept 25 in
- "An unknown category name is replaced by a keyword guess." | src/prodmaster/ai.py:66 | fake endpoint answering "Toasters": keyword guess, labelled "model answer rejected"
- "With no model set, you get a labelled keyword guess." | src/prodmaster/ai.py:94 | LLM_GATEWAY_URL unset: "Keyword guess (no model)"
- "The same happens when the endpoint refuses the connection." | src/prodmaster/ai.py:103 | URL on a closed local port: same label, "model unavailable"
- "The guess is weak: without a model it misses half of the evaluation lines." | src/prodmaster/ai.py:47 | ai.evaluate() and the browser run with no endpoint: 3 of 6 correct
- "Matching is scored on screen against known answers." | src/prodmaster/core.py:146 | browser run: the line under Match review gave merged, wrong, precision and recall
- "Each sample row carries its true item, and the page counts wrong merges and true pairs found." | src/prodmaster/core.py:146 | same run
- "a run is refused if the last accepted run started under ten seconds earlier." | src/prodmaster/api.py:126 | two POSTs to /api/eval in a row: 200 then 429
- "Model replies: some malformed replies, such as a category sent as a list, make the suggestion request fail." | src/prodmaster/ai.py:66 | fake endpoint answering {"category":["x"]}: HTTP 500
- "It also sends a visitor id, taken from `X-Forwarded-For` when present, often the visitor's IP address." | src/prodmaster/api.py:85 | fake endpoint received X-Visitor-Id equal to the first address in the header
- "Item GI-10001 appears with each field's winning value, the feed it came from, and its source rows." | src/prodmaster/core.py:78 | live demo and local browser run after reset
- "Under **Golden catalog**, press GI-10025." | src/prodmaster/core.py:78 | same runs: GI-10025 was held for "missing connection"

- "The figures describe this small invented sample only." | src/prodmaster/static/index.html:91 | browser run: the line under Match review says it is scored for this sample

## Not run

- Docker build and run: not tried.
- Run it used port 8950 instead of 8000.
- A real model was tried only through the live demo, not locally.

## Pictures

Pending: docs/main.webp and docs/after.webp are added by a script.

## Unsure

- "often the visitor's IP address" depends on the proxy in front of the app, which is not in the code.
