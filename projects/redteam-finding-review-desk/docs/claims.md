# Claims

- "A finding is replayed before it is graded." | src/review.ts:35 | live demo RT-102, RT-104, RT-106; npm test
- "Severity comes from points, not the red team's grade." | src/review.ts:19 | live demo score tables
- "Nine points or more is critical, seven or more high." | src/review.ts:30 | live demo: score 9 and 10 critical
- "The gate uses the same replay." | src/review.ts:98 | live demo: quick patch blocked with 5 failing, fixes allowed
- "The model only words the message." | src/note.ts:13 | live demo draft; npm test rejects an invented figure; the live draft said no fix was needed and passed the check
- "The verdict, grade and ticket come from code." | src/review.ts:35 | read; no model call in review.ts
- "Model limit: 20 drafts a minute for the whole server." | src/server.ts:40 | read; not run
- "The inbox holds the eight findings." | src/findings.ts:40 | GET /api/scorecard reported 8
- "Grading the grader" | static/index.html:47 | live demo

- "For seven of the eight findings a normal request runs beside it as a control." | src/findings.ts:263 | read; second reader ran all eight

## Not run

- The model limit.

## Unsure

- none

## Pictures

- pending
