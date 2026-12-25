# Claims

- "The model reads, code picks the advisor." | src/route.ts:9 | read route(); ran the sample inquiries, routing table shows code reasons
- "A model reading is checked before use." | src/extract.ts:64 | checkReading; live demo showed two failed and the rules fallback
- "A failure falls back to the rules reading." | src/extract.ts:117 | npm test: playing down a safety signal is overruled; live demo rejection
- "The checks do not judge the wording, so a wrong fact written in words passes." | src/extract.ts:58 | checkReading on "She is ninety one and lives in Tucson" passed
- "Common contact details are removed before the model is asked." | src/extract.ts:6 | redact(): 602-555-0142 style and a@b.co replaced; other formats left
- "A repeat is ignored while the first lead is on the desk." | src/pipeline.ts:39 | upper case and spaces: duplicate; added "!": new; other language: duplicate; second reader ran the 30-lead cap
- "The desk holds the 30 newest leads." | src/pipeline.ts:45 | second reader ran it
- "A failed delivery is kept." | src/pipeline.ts:92 | live demo with CRM down: four failures, dead letter, Replay delivered
- "After four tries the lead waits for Replay from dead-letter queue." | src/pipeline.ts:8 | live demo
- "Retries: the waits are 500, 1000 and 2000 ms." | src/pipeline.ts:89 | live demo timeline
- "The server keeps at most 200 desks and 30 leads per desk." | src/app.ts:22 | read; 30 at src/pipeline.ts:47, not run
- "Eval: 19 hand-written inquiries, scored on the rules reader." | src/eval.ts:11 | GET /api/eval returned cases 19

## Not run

- `npm start` was run as `node dist/src/main.js`, which is the same command, on another port.

## Unsure

- none

## Pictures

- pending
