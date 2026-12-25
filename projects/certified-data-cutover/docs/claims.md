# Claims

- "Parity is compared row by row, not on the grand total." | src/cutover/store.py:126 | live app, Run parity check on the rental report: a table with one line per clinic and yes or no on each
- "The server matches each clinic, region or month across both sides." | src/cutover/store.py:129 | read compare(); live app showed clinic rows and month rows
- "Before any merge, the rental report's grand totals agree while four rows differ." | src/cutover/store.py:28 | live app before merging: old 34+44+19+23+21+16=157, new 21+13+22+22+19+23+21+16=157, result "failed: 4 rows differ"
- "It compares only the figure each report shows, not the records behind it." | src/cutover/store.py:38 | read the six parity queries: each returns (row key, count or sum)
- "Certify, retire and publish are checked by the server." | src/cutover/store.py:142 | local server: POST certify before parity gave 409, retire before certify 409, publish 409
- "It refuses certification without a passed parity check, retirement without certification, and publication while a publishing rule fails." | src/cutover/store.py:154 | same three POST calls; live app showed "Blocked: ..." on Publish report
- "The buttons stay clickable out of order, and there is no sign-in, so anyone can take these steps in the right order." | src/cutover/static/index.html:57 | read btn(): a button is disabled only once its own step is done; api.py has no authentication
- "A similar name does not merge two accounts." | src/cutover/store.py:167 | live app: Merge on the pair with 78% name match and a different tax ID was refused
- "A merge needs a matching tax ID and a decision; the app does not merge by itself." | src/cutover/store.py:168 | same click, and POST /api/pairs/3/merge gave 409
- "The rule relies on the tax ID being right: two records with the same wrong ID could be merged." | src/cutover/store.py:168 | read decide(): tax_id equality is the one test
- "Each of the three rules is one SQL query you can open on screen, with a score, an owner and a threshold." | src/cutover/store.py:50 | live app, Master data shows three rules, each with an SQL disclosure
- "They report only: a low score does not block certification or publishing by itself." | src/cutover/store.py:142 | certify, retire and publish never call quality(); wear was certified while Clinic account could still be low
- "All three now succeed." | src/cutover/store.py:142 | live app: parity passed, model certified, old report retired
- "Publish gate | One submitted report, checked against five publishing rules" | src/cutover/store.py:196 | live app lists five rules

- "A log of completed actions and blocked publishes, newest first" | src/cutover/store.py:230 | read every self.log call: refusals are logged only for publish
- "A refused merge, certification or retirement is not logged." | src/cutover/store.py:168 | the refusal is raised before the log call in decide, certify and retire

## Not run

- `pip install -e ".[dev]"`, `pytest` and `uvicorn` were run on Python 3.13 in a copy of the folder, not on 3.11.
- The Dockerfile was not built.

## Pictures

Pending: docs/main.webp and docs/after.webp are linked and will be added by a script.

## Unsure

Nothing.
