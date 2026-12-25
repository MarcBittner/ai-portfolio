# Claims

- "Permissions are applied before search." | src/ragconnector/answer.py:100 | ran as Dev on the live page: compensation and Harbor Rail questions find nothing; `python -m ragconnector.evals` gave "not entitled sees nothing 11/11"
- "The limit: this covers questions only. The mapping request returns the text of each accepted record to any visitor, with no sign-in." | src/ragconnector/api.py:55 | POST /api/map {"source":"share"} returned the compensation record text
- "A proposed mapping must pass checks." | src/ragconnector/mapping.py:44 | live page: wrong mapping blocked. Python: mapping with title and body swapped on the wiki export returned ok True
- "Its five fields must exist, ids must be unique and access lists may hold only known directory groups." | src/ragconnector/mapping.py:42 | live page: "seen_by" mapping blocked
- "A model answer is checked against its records." | src/ragconnector/answer.py:58 | Python with a fake model: "ninety dollars [F-3]" was accepted as checked; tests cover a wrong digit and a record not retrieved
- "It must cite a retrieved record." | src/ragconnector/answer.py:55 | tests: an uncited or unretrieved record is rejected
- "After commas are dropped, a run of plain digits found nowhere in those records gets the answer thrown away." | src/ragconnector/answer.py:60 | `pytest -q`: "90 dollars" rejected
- "A bad token or a stale permission list stops the question." | src/ragconnector/answer.py:90 | live page: edited, expired and stale cases all refused with "Nothing was searched."
- "A changed, expired or malformed token is refused, and so is a list older than 15 minutes." | src/ragconnector/identity.py:45 | live page and evals "bad token refused 3/3", "stale permissions refused 1/1"
- "The log stores no question or record text." | src/ragconnector/audit.py:19 | live page log shows hashes and ids; tests check no "Harbor" in the log
- "The limit: a guessed question can be matched to the hash, and removing the newest entries is not detected." | src/ragconnector/audit.py:41 | Python: verify(log without its last entry) returned ok True; hash is unsalted SHA-256
- "A record with no access list, or one matching a narrow pattern such as \"ignore previous instructions\" on one line, is not indexed." | src/ragconnector/mapping.py:58 | evals and tests: W-4 and C-19 quarantined; a line break inside the phrase passes
- "Some `sk-` keys and some numbers written as 000-00-0000 are replaced in titles and text before indexing." | src/ragconnector/mapping.py:16 | tests: W-2 key and C-17 number removed; "SSN521-44-9013" passes
- "The audit log lives in memory in one process and keeps the last 200 entries." | src/ragconnector/audit.py:8 | read the code

## Not run

- Docker image and the install files (Helm, Terraform): not built or applied.

## Pictures

- pending

## Unsure

- none
