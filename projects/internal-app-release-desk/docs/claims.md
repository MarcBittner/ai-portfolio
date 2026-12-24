# Claims

Run on a local copy (Node 22, PostgreSQL 16) with a scripted Chromium. The question router was tried with a small local stand-in for the model that returned fixed replies.

- "A model can pick a lookup, not write the answer." | src/server/ask.ts:37, src/server/ask.ts:44, test/api.test.ts:67 | Stand-in replies: a made-up "deploy" lookup and plain prose fell back to keywords. "blocked_apps" for a payroll question was used as chosen.
- "The audit is rules, not a model." | src/server/audit.ts:82, src/server/audit.ts:100, src/server/audit.ts:103 | Pasted the three cases into Check a file: "No findings for this file."
- "A route written as an arrow function, SQL joined with plus signs, and a sign-in check behind a false condition all came back with no findings." | src/server/audit.ts:100, src/server/audit.ts:101, src/server/audit.ts:103 | Same run.
- "A builder cannot sign off their own app." | src/server/workflow.ts:42, test/audit.test.ts:32 | Chose the builder and pressed Sign off: refused.
- "A change after sign-off cancels it." | src/server/workflow.ts:56, src/server/workflow.ts:25 | Added one space and saved: the page said the sign-off no longer counts, and Deploy was refused.
- "A new notice is found by the audit at deploy." | src/server/workflow.ts:53, src/server/store.ts:92 | Read from the code: deploy runs the audit again with the current notices.
- "Deploy takes away secrets the code does not read." | src/server/workflow.ts:58, src/server/audit.ts:189, test/audit.test.ts:43 | Deployed: the log says the unused chat token was removed. The limit is read from the search pattern.
- "A clean app gets a critical finding, due in 7 days." | src/server/audit.ts:29, src/server/store.ts:118 | Ran the scan and read the due date.


## Not run

- The live address: this network refuses it, so the steps were done on a local copy.
- `docker build`: no Docker service here. The commands under Run it were run instead.
- A real language model: none is reachable here.

## Pictures

- `docs/main.webp` and `docs/after.webp` are linked and still to be made.

## Unsure

- `package.json` names no licence. The badge follows the LICENSE file.
- The Dockerfile uses PostgreSQL 15. The app was run here on 16.
