# Claims, checked against the code

Each quoted sentence is followed by the place in the code and by what was run. "Local run" means the commands under Run it, in a clean copy.

- "Written rules find outdated code. Seven text patterns decide, and each finding says why. The model is not asked. The limit: old code without a pattern is missed. A retired embeddings call got past it in our test, and replacements are not run." | src/sprintlab/drift.py:9 | Browser: 3 findings on 2 slides. Break attempt: openai.Embedding.create and an old LLM import were not found
- "A falling score blocks a team. A drop of more than 0.03 between the last two runs means not ready, however good the latest number looks. The limit: a slow slide of 0.02 per run is not noticed." | src/sprintlab/teams.py:43 | A copy of the ready team with a judge score going from 0.95 to 0.85 is not ready. Break attempt: five runs falling 0.02 each stay ready
- "Lecture cells show the code that ran. The source on the page is read from the function behind the cell. The limit: helper functions are not shown, and the reranker is a word matcher standing in for a trained one." | src/sprintlab/api.py:76 | Browser: cell 4 shows evaluate(), which calls helpers that are not printed
- "A model's note may not add a figure. If the reply holds a number that is not in the facts, a template is shown instead and the label says so. The limit: only digits are compared. A number written as a word, or a right number in the wrong place, gets through." | src/sprintlab/llm.py:34 | Stub model in the browser: "There are 9 problems." was replaced by the template. Break attempts: "Nine patterns" and "4 patterns on 3 slides" were accepted
- "The ranking score rises from 0.907 to 0.944 with the rerank step." | src/sprintlab/retrieval.py:98 | Browser: MRR 0.907 and 0.944, two questions listed at rank two
- "Written rules find outdated code. Seven text patterns decide, and each finding says why. The model is not asked. The limit: old code without a pattern is missed. A retired embeddings call got past it in our test, and replacements are not run." | src/sprintlab/drift.py:9 | len(drift.RULES) is 7
- "Data: three lessons, 12 passages, 18 questions and three teams, written into the code. The app stores no visitor input." | src/sprintlab/retrieval.py:21 | Counted: 12 passages, 18 questions, 3 lessons, 3 teams
- "Known fault: the note button on the team tab stays silent until the one on the first tab has been pressed." | src/sprintlab/static/index.html:43 | Browser: pressing it first does nothing, because both buttons share the id nb; after the lesson note it works

## Not run

- A real model: a local stub endpoint with fixed replies was used.
- The live address: the network of this session refuses the host. The Try it steps were done in Chromium against a local run.
- The container image: no container engine was running here. The README prints no container command.
- The badge and link addresses outside the repository were not opened, for the same network reason.

## Pictures

- `docs/main.webp`: pending
- `docs/after.webp`: pending

## Unsure

- That the live address serves this version of the code. It is taken from the old README.
