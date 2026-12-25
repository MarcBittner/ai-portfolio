# Claims in the README

- "Findings come from running the jobs." | src/pipeaudit/desk.py:56 | live page: six findings from the four jobs
- "The job queries run on the same 1,500 episodes, and jobs that feed something are compared cell by cell." | src/pipeaudit/data.py:20 | live page: 1500 episodes, side by side table
- "A person settles the two disagreements." | src/pipeaudit/pipelines.py:47 | live page: both answers needed before retiring; tests/test_desk.py
- "The new query takes the two answers you pick, logged under the name in Your name." | src/pipeaudit/desk.py:106 | live page: decided by Demo reviewer
- "A release is compared with what was signed off." | src/pipeaudit/desk.py:162 | live page: 0 cells differ; test_a_fix_that_rewrites_old_rows_is_blocked
- "A batch that fails its checks gets no high-risk count." | src/pipeaudit/desk.py:198 | live page: Tuesday and Wednesday held
- "A source fails when more than 20% of its weights are under 100." | src/pipeaudit/desk.py:132 | read checks()
- "A score shift fails at a population stability index of 0.2." | src/pipeaudit/desk.py:147 | read checks()
- "and holds a day's data that fails its checks" | src/pipeaudit/desk.py:198 | live page
- "the page keeps an id in the tab's session storage, and each id has its own copy of the data in memory." | src/pipeaudit/static/index.html:41 | read; test_api_visitors_are_separate_and_mcp_answers
- "The server keeps the 40 most recent copies, and a restart clears them." | src/pipeaudit/api.py:16 | read desk_for()
- "accuracy on 400 held-out episodes must reach an AUC of 0.72" | src/pipeaudit/desk.py:158 | live page AUC 0.768
- "Release gate: accuracy on 400 held-out episodes must reach an AUC of 0.72." | src/pipeaudit/desk.py:158 | cut=1100 of 1500 rows; live page AUC 0.768

## Not run

- `jupyter` was not used to open the notebook; pytest runs its code cells.
- The Run it commands were run in a copy of the project folder outside the repository, with a different port.
- `docker build`: the README prints no Docker command.
- The MCP endpoint on the live address was not called.

## Pictures

Pending: docs/main.webp and docs/after.webp are added later by a script.

## Unsure

Nothing.
