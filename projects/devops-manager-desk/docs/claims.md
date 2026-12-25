# Claims

- "Code writes the record part of the notes." | src/opsdesk/notes.py:54 | drafted notes on the live address and locally; record lines matched the data
- "Model questions are checked as a set." | src/opsdesk/notes.py:31 | read problem(); tests/test_notes.py passed in the 14 pytest tests
- "They are dropped together if there are fewer than two, or they hold a listed judging word such as "lazy" or a run of digits that is nowhere in the record (1 is let through)." | src/opsdesk/notes.py:31 | read problem(); pytest 14 passed
- "The page says where the questions came from." | web/src/Team.tsx:68 | live page showed a model source line; local page without a gateway showed the record source line
- "The readiness review parses the files." | src/opsdesk/readiness.py:96 | Run readiness review: 8 blockers and 3 warnings, then 0 and 0 on the passing example
- "It parses the Kubernetes YAML and the Terraform and applies nothing." | src/opsdesk/readiness.py:16 | same run
- "Four summary cards stay above the screens: night pages, overdue actions, services not ready and cloud spend." | src/opsdesk/state.py:79 | saw the four cards on each tab in Chromium
- "The first card reads 7 of 9 night pages on one person, and a warning says Sam is primary again in weeks 1 and 3." | src/opsdesk/metrics.py:29 | Reset data, live and local
- "session-gateway shows 8 blockers and 3 warnings." | tests/test_readiness.py:15 | live and local
- "It reads Ready for production, and the third card drops from 3 to 2." | src/opsdesk/state.py:84 | live and local

- "Known fault: some unusual YAML fails the review and breaks the shared data." | src/opsdesk/api.py:118 | second reader posted an extra document holding 2024-13-45; review and /api/desk returned 500

## Not run

- Docker image: not built.
- Local run with a model gateway: none available. The live address answered with a model.

## Pictures

Pending: docs/main.webp and docs/after.webp are added later by a script. The old docs/screenshot.png is no longer linked.

## Unsure

Nothing.
