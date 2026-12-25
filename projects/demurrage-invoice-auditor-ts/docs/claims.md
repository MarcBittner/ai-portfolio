# Claims

- "Press `Audit invoice`. You see $10,890 billed, $3,640 to dispute, $400 that needs a person and 2 of 11 lines correct." | src/truth.ts:19 | live demo step 1
- "With a reading of November 11 to 12, the amount to dispute goes from $3,640 to $4,240." | src/truth.ts:20 | live demo step 2
- "**Rules in code set the amounts.**" | src/rules.ts:101 | npm run eval; live audit
- "**A model reading of a notice is checked.**" | src/ai.ts:32 | npm test bad proposals; live demo rejected a model reply
- "The limit: the check does not read meaning, so \"November 2026\" can be taken as November 20." | src/ai.ts:17 | read checkProposal and datesIn
- "**The opening is checked for amounts.**" | src/ai.ts:98 | npm run eval invented amount; read checkLetter
- "The limit: cents are dropped, so $4,240.80 passed on the live demo, and other ways of writing an amount go unchecked." | src/ai.ts:104 | live demo step 4 showed Disputed total $4,240.80 with the check passed
- "**A send needs a name and a checked draft.** The server refuses a blank name." | src/desk.ts:120 | live refusal; read send and apply
- "A line that is neither a repeat nor late goes to a person when two records give different ready, pickup or return dates that change its amount." | src/rules.ts:136 | live demo line L9
- "Each entry carries a shortened SHA-256 hash of itself and the one before, so a changed entry breaks the chain unless its hashes are recomputed." | src/desk.ts:30 | read verifyChain; live log verifies
- "The server keeps 50 browser sessions and drops the least recently used session." | src/server.ts:12 | read deskFor
- "Notice text is cut at 500." | src/schema.ts:86 | read the readNotice resolver
- "`npm run eval` scores 16 labelled invoice lines and 4 notices on the date rules" | src/evaluate.ts:32 | npm run eval: cases 16, notices 4/4

## Not run

- A model gateway on the local copy: local runs used the date rules and the template. Model replies were seen only on the live demo.
- `docker build`: not printed and not run.

## Pictures

Pending: `main.webp` and `after.webp` are added later by a script.

## Unsure

Nothing.
