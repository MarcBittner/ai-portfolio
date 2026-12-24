# Claims

Local app in a clean virtual environment with the listed dependencies, walked with Playwright. `python -m pytest -q`: 40 passed. A stub model server was used for the null reply.

- "Code decides the verdict." | src/sandbox_lifecycle/lifecycle.py:184 | Ran all seven jobs with no model; verdicts matched.
- "The wording is barely checked." | src/sandbox_lifecycle/explain.py:53 | Read narrate().
- "An empty or very long reply is dropped." | src/sandbox_lifecycle/explain.py:53 | Read narrate().
- "An edited record breaks the chain." | src/sandbox_lifecycle/audit.py:96 | Pressed the tamper button: chain broke at the edited record.

- "The model is called after the verdict is set and cannot change it." | src/sandbox_lifecycle/lifecycle.py:184 | Read _finish: the verdict is stored before narrate().
- "A Python audit hook refuses much of what a job should not do." | src/sandbox_lifecycle/runner_child.py:64 | Red-team suite: 15/15 blocked.

## Not run
- The live address: this session's network refuses it.
- A real model server: none was available.

## Pictures
Pending: docs/main.webp and docs/after.webp are added later by a script.

## Unsure
- That the live address is up.
