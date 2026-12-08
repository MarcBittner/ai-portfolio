# aba-session-note-claim-desk

After a therapy session, the technician writes a rough, timed note: "10:00-10:45 worked on mands and tacts with tablet reinforcers". Someone then has to turn that note into a claim: which lines are billable, under which service code, how many 15-minute units, whether this person is allowed to bill that code, and whether the child's insurance authorization still has units left. Mistakes show up weeks later as denied claims.

This demo is that step. A model helps decide what kind of time each messy line is. Code counts every unit and checks every rule. A person confirms before anything is submitted, and submitting twice never uses the authorization twice. Children, providers, limits and rates are all invented.

**Live:** https://aba-session-note-claim-desk.demo.tanglement.ai

## Try it (about three minutes)

1. Open the page, keep *Technician day, messy notes, near the limit* and press **Build claim**. Rules code three lines. Two lines are held because no known phrase matches.
2. Press **Ask the model to code the held lines**. The model may only answer with a service code, and the page names the tier that answered (a small CPU model says so). It will sometimes be wrong; change any code before you confirm.
3. Read **Units by code**. A technician cannot bill caregiver guidance, and only 12 direct units are left in this child's authorization, so code denies the rest and says why. Press **Confirm and submit**, then press it again: the second press is recognised as the same claim.
4. Pick *Two lines claim the same hour*. Submitting is blocked. Edit a time in the note box (09:45 to 10:00) and build again.
5. Pick *Supervisor day with an assessment nobody authorized*: the assessment is coded correctly but has no authorized units, so it shows as denied before submission rather than after.
6. In the evaluation table press **Check gate** on v2. It is blocked because it codes "Parent canceled" as parent guidance.

## Why it is built this way

- **The model never counts or decides money.** It proposes one code for one line. Units, credentials, authorization and amounts come from small tested functions in integer units and cents.
- **A proposal is not a fact.** A model answer is checked against the allowed codes, and against the rule candidates when the rules saw an ambiguity. The server refuses to submit a line that differs from the rules unless staff confirmed it.
- **Wrong billing costs more than a slow review.** An uncoded line is not billed. The evaluation gate counts minutes billed in error, not just accuracy.
- **Submitting is idempotent.** The claim id is a hash of child, provider, date and the final coded lines.
- **Small on purpose.** One page, Node's built-in HTTP server and test runner, state in memory per session. The note box is editable, so the demo works on your own wording, not only the samples.

## Technical details

- Stack: TypeScript (strict) on Node 20, no framework, no database, no build step in the browser (plain JavaScript, not React). In production the ledger would sit behind a document store such as Firestore keyed on the claim id, which gives the same idempotency.
- `src/notes.ts` timed-line parser with line-level errors; `src/classify.ts` phrase rules; `src/adjudicate.ts` 8-minute rule (minutes are summed per code per day, 15 minutes per unit, remainder of 8 or more adds one), credential rules, authorization cap, overlap detection; `src/ledger.ts` idempotent submit; `src/llm.ts` shared gateway client (`LLM_GATEWAY_URL`, `max_tokens` 12, temperature 0); `src/eval.ts` labelled set and gate.
- Invariants tested: authorized + denied always equals units, used never passes the limit, overlapping lines never submit, a model answer outside the rule candidates is rejected, submitting twice changes nothing.
- Evaluation: 33 labelled note lines; `npm run eval` prints per-version counts and gate results and exits non-zero if production fails its own gate (no wrong line, at most 30% held for staff, at least as many correct as production).
- Without `LLM_GATEWAY_URL` the model button is disabled and everything else works offline.
- Run: `npm ci && npm test && npm run eval && npm run build && npm start` (port from `$PORT`, default 8080). Container: `docker build -t aba-claim-desk . && docker run -p 8080:8080 aba-claim-desk`; `GET /health` returns 200. Memory limit 192 MB in `oracle.conf`.
