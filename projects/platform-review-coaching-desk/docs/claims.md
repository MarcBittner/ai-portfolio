# Claims

- "The standard is code." | src/standard.ts:21 | npm test 6/6; walked PR-412 to PR-433 on the live demo
- "Each rule is a line pattern or a missing-line check, so it can miss the same mistake written another way." | src/review.ts:21 | read findings()
- "It reports only the first matching line." | src/review.ts:25 | read
- "Thirteen rules cover Terraform, Kubernetes, pipelines, database migrations and application code." | src/standard.ts:21 | counted TF 3, K8 3, CI 3, DB 2, TS 2
- "Security rules take no waiver." | src/review.ts:35 | pressed Grant waiver on TF-01 on the live demo: refused
- "Four rules refuse one: open network access, wildcard permissions, long-lived cloud keys in a pipeline and SQL built from input." | src/standard.ts:22 | read the waivable flags: TF-01, TF-02, CI-01, TS-01
- "The reason must be at least 30 characters and the length 1 to 30 days." | src/review.ts:36 | test "a dated, owned waiver lifts the finding only on its own change" passed
- "Nothing counts the days down, and a waiver lasts only while the page stays open." | web/main.tsx:18 | read: waivers are page state, no date stored
- "A note is checked before it is accepted." | src/app.ts:37 | vague note refused on the live demo, drafted note on PR-430 accepted
- "It must be at least 60 characters, name the line of each open finding, and avoid a short list of blaming phrases." | src/review.ts:81 | live demo listed the judging word, both missing lines and the length
- "The note suggests a growth task." | src/review.ts:83 | read coachingNote
- "Limits: an API request over 20000 characters is rejected." | src/server.ts:16 | read

## Not run
- `npm start`: not started locally; Try it was done on the live demo. `npm ci`, `npm test` and `npm run build` were run.
- Review your own snippet: covered by the API test, not clicked.

## Pictures
pending

## Unsure
- none
