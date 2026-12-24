# Claims

- "Code ranks, the model only words it." | src/fixqueue/engine.py:143 | live page ranked the plan before any note was requested
- "A note is checked for numbers." | src/fixqueue/llm.py:38 | grounded("Save $5000.") false; "This saves $4100 a month." and "Save five thousand dollars." true
- "A cost cut is priced against its risk." | src/fixqueue/engine.py:185 | live: one task refused ($2,250 against $1,500), smaller CI runners allowed
- "A dependency comes first." | src/fixqueue/engine.py:197 | apply(deploy-rollback) raised "Do this first"
- "It works without a model." | src/fixqueue/llm.py:60 | local POST /api/note with no gateway returned "built-in text (no model configured)"

- "All open findings" | src/fixqueue/static/index.html:45 | opened it on the live page; it listed the findings not in the plan

## Not run

- Nothing. Try it steps were run on the live address, and the Run it commands in a copy of the folder.

## Pictures

- Pending. docs/main.webp and docs/after.webp are added later by a script.

## Unsure

- None.
