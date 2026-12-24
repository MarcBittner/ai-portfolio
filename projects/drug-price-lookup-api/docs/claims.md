# Claims

Run on a local copy, Python 3.11 and PostgreSQL 16. "Stub" is a small local server that answers `/v1/chat/completions` with a text of our choice.

- "Code finds the record, the model only words it." | src/drugref/assistant.py:116 | app with the stub: the request to the model held the finished record; the answer to "March 2026" used 2026-03-01
- "Plain code picks the drug and the date from the question and runs the same lookup as the API, under the caller's role." | src/drugref/assistant.py:108 | read in the code; both paths call price_record
- "A reply with a price that is not on file is thrown away." | src/drugref/assistant.py:64 | app with the stub: "$3,300.00" and "EUR 5" gave the fixed sentence; pytest, test_a_reply_that_strays_from_the_record_is_replaced
- "A price spelled out in words, or the net price called the list price for an analyst, gets through." | src/drugref/assistant.py:64 | app with the stub: "two thousand one hundred" and "list price is $2,105.40" both passed every check
- "The database refuses the net price too." | src/drugref/schema.sql:36 | pytest, test_database_itself_refuses_the_net_view_and_any_write
- "Limit: **Run known-answer checks** runs its analyst questions for whoever is signed in, so member services can read two sample net prices there." | src/drugref/handlers.py:143 | app as Member services: the table showed $2,105.40 and $512.30
- "A missing price is called missing." | src/drugref/index.html:86 | pytest, test_missing_data_is_reported_as_missing_not_zero; Arvelix asked for 2025-01-01 returned no price
- "Limit: a rejected row leaves the older price standing, and only the **Price files** tab tells you." | src/drugref/data/list-price-2026-07.csv:4 | app: Quillara on 2026-12-15 shows $1,875.00 from January, its July row is rejected as zero
- "Four files, rows loaded against rows read, and why a row was rejected" | src/drugref/data/files.json:1 | counted on the Price files tab
- "Seven questions with known answers, and a box to test a sentence of your own" | src/drugref/data/known_answers.json:1 | Run known-answer checks: 7 of 7 passed
- "Set **Price as of** to 1 January 2027 and the list price becomes $3,495.00." | src/drugref/data/list-price-2027-01.csv:2 | done in the app
- "The file `list-price-2026-07.csv` has three rejected rows, each with its reason." | src/drugref/data/list-price-2026-07.csv:4 | done in the app

## Not run

- The live address: this network refuses it. The Try it steps were done in a browser on a local copy, without a model.
- The Docker image: no Docker daemon here. The sentence about it was read in `Dockerfile` and `start.sh`.
- The Terraform: read only.
- A real language model: the stub stood in for it.

## Pictures

- Pending: `docs/main.webp` (Lookup) and `docs/after.webp` (AI answer checks after Check this answer).

## Unsure

- Nothing left.
