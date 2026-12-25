# Claims

- "The model drafts, a person applies." | src/server.ts:116 | Preview then Apply on the live demo
- "If the rules moved after the preview, the server refuses it and asks for a new one." | src/server.ts:117 | npm test, stale draft refused
- "The draft is limited to five known rules." | src/draft.ts:13 | npm test, unknown rule ignored
- "A number the model adds is held back." | src/draft.ts:57 | npm test, held back number
- "Two weeks\" becomes 2 days there" | src/draft.ts:79 | rule-based reader with "Set the grace period to two weeks"
- "A missing model does not stop the work." | src/draft.ts:142 | npm test; ran with no LLM_GATEWAY_URL
- "A repeated event is applied once." | src/pipeline.ts:167 | live traffic: evt-02 reported duplicate
- "An early event waits." | src/pipeline.ts:87 | live traffic: evt-04 held, then released
- "A success reply is not taken as proof." | src/pipeline.ts:200 | live demo: data platform held 0 of 8 while the sender said delivered
- "6 members stuck, 2 questions for Marketing and 12 records missing" | src/traffic.ts:5 | step 1 on the live demo
- "for up to 200 browsers" | src/server.ts:22 | read session()
- "a delivery is marked failed after 4 tries" | src/pipeline.ts:7 | npm test
- "The list reads \"Nothing is missing.\"" | web/main.tsx:185 | step 5 on the live demo

## Not run

- Run it: `git clone` was not run; a copy of the folder was used.
- Try it: all five steps were done on the live address with a headless browser.

## Pictures

Pending.

## Unsure

Nothing.
