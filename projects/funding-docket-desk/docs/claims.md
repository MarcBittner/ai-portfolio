# Claims in the README and what backs them

- "Press **Reset sample data**, then "Read 23 new documents"." | src/docket/db.py:65 | read off the button after a reset: 22 documents and one repeat
- "Known layouts are read without a model." | src/docket/reader.py:93 | tests/test_desk.py test_labelled_lines_never_go_to_the_model; with a stub model running, only the plain-sentence letter reached it
- "A model reading waits for a person." | src/docket/api.py:61 | tests/test_desk.py; with a stub model the letter passed its checks and stayed in review until accepted
- "Each proposed value must be in the document." | src/docket/reader.py:47 | tests/test_desk.py; proposed the insurer as the homeowner: this check accepted it, and the name check in rules.py compares it with the file
- "Code decides what clears, not the model." | src/docket/rules.py:43 | accepted a failing letter by hand, then lowered a rule: the document stayed accepted, which the README says
- "The preview uses the same calculation as the real change." | src/docket/api.py:179 | tests/test_desk.py; previewed, then applied: the same three files moved

## Not run

- Try it on the live address: this machine's network refuses it. The steps were clicked through on a local copy.
- Step 3 with a real model: no gateway here. It was run with no model and with a stub model.
- `docker build`: the Debian package mirror the Dockerfile needs was not reachable, so the README gives the commands without Docker.

## Pictures

Both pending, taken later by a script.

- `docs/main.webp`: the page after step 1, with the four totals and the docket table.
- `docs/after.webp`: step 4, the two changed rules and the three files listed under the preview.
