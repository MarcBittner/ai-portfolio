# What backs the README

Each line: the sentence, where the code is, what was run.

- "The model does not write the answer." | src/memgraph/retrieve.py:94 | read the code: `ask` calls no model; browser walk with no model
- "A new fact closes the old one without erasing it." | src/memgraph/db.py:29 | browser walk with the Seattle note; pytest test_new_note_closes_the_old_fact_and_replay_adds_nothing; the reset does truncate, so the limit is stated
- "It can answer from what was known at the time." | src/memgraph/db.py:24 | browser walk: Marco with notes to 1 November, Priya with notes to 15 December
- "A fact suggested by a model is checked first." | src/memgraph/extract.py:117 | passed a wrong relation with both names in the note: it was kept, so the limit is stated; a name not in the note was rejected

## Not run

- The live address: the network of the machine that wrote this refuses it. The steps were walked on a local server.
- A real language model: the box to ask one was left clear in the browser walk. The check was tried with suggestions passed in directly.

## Pictures

- docs/main.webp and docs/after.webp are pending. They come from a script later.

## Unsure

- Nothing open.
