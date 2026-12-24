# What backs the README

Each line: the sentence, where the code is, what was run.

- "Rules make the plan, not the model." | src/priodesk/plan.py:17 | pytest; read the code: the planner calls no model
- "The model gets codes, not customer names." | src/priodesk/brief.py:10 | read the text sent in the browser walk; pytest test_model_never_sees_account_names_or_learners
- "Code checks the note before you see it." | src/priodesk/brief.py:25 | drafts with a missing account, an extra one and a new figure: rejected; "down 99%" and "5 million dollars" passed, so the limit is stated
- "Data checks run before the page has data." | Dockerfile:5 | ran the dbt build: 15 checks pass; added a repeated account to a copy: the build stopped with exit code 1
- "Two departments counted active learners as 3,485 and 107." | src/priodesk/warehouse.py:28 | browser walk and the build's own data
- "The agreed count is 1,316, with the SQL below it." | src/priodesk/warehouse.py:30 | browser walk and the build's own data
- "**Data:** thirteen requests, 60 accounts and 3,670 learner seats, as of 4 January 2027." | src/priodesk/requests.py:11 | counted the rows of the seed files and the request list

## Not run

- The live address: the network of the machine that wrote this refuses it. The steps were walked on a local server.
- A real language model: the browser walk used the fixed template. The note check was tried with drafts passed in directly.
- The image build: the same dbt build was run on its own instead.

## Pictures

- docs/main.webp and docs/after.webp are pending. They come from a script later.

## Unsure

- Nothing open.
