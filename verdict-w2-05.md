BACK 6

Six of the ten projects have no false line. A browser was used, on local copies only: this environment's network refuses all ten live addresses. "Try it not walked" therefore stands for the live demo of every project. On local copies of the same code, in a fresh Chromium session, all steps of all ten gave the results the READMEs describe.

Read: `claude/readme-w2-05-io5upz` at 3701f26ef. The batch changes only `README.md` and `docs/claims.md` in the ten projects.

| Project | False lines | Vague lines | Try it | Check |
|---|---|---|---|---|
| content-component-release-check | 0 | 0 | live: not walked; local copy: ok | pictures missing, addresses not checkable |
| delivery-integration-webhook-console | 0 | 1 | live: not walked; local copy: ok | same |
| flagged-note-triage | 1 | 0 | live: not walked; local copy: ok | same |
| headless-component-library | 0 | 0 | live: not walked; local copy: ok | same |
| lettings-agent-workbench | 0 | 0 | live: not walked; local copy: ok | same |
| license-renewal-desk | 3 | 0 | live: not walked; local copy: ok | same |
| medallion-merge-sync-dashboard | 0 | 1 | live: not walked; local copy: ok | same |
| phi-database-terraform-gate-ts | 0 | 0 | live: not walked; local copy: ok | same |
| security-exception-approval-hub | 1 | 0 | live: not walked; local copy: ok | same |
| shared-drive-move-desk | 1 | 1 | live: not walked; local copy: ok | same |

Check: `check.py` exits with faults on all ten, of two kinds only. `docs/main.webp` and `docs/after.webp` do not exist yet in any project, so no picture was reviewed. The address faults come from this network, which refuses the badge, demo and library sites, so whether those links work is unknown. It found no other kind of fault.

Tests: `npm test` passes in all ten, with the counts the READMEs give (license-renewal-desk against a real PostgreSQL). The evaluations of lettings-agent-workbench (14 of 14) and phi-database-terraform-gate-ts (13 of 13, fixes 5 of 5) also match.

## Findings

FALSE

- `projects/license-renewal-desk/README.md:43` | FALSE | "If the server stops in the middle of a payment, the renewal stays marked as charging until a person sorts it out." | Starting the server drops and refills all tables (`src/main.ts:9`, `src/db.ts:6`, `src/db.ts:84`). Run: killed in the middle of a payment, the row said `approving`; after the restart it said `received`. Line 85 of the same README says a restart brings the sample data back. The page also has no button to sort out a stuck renewal, only the reset.
- `projects/license-renewal-desk/README.md:34` | FALSE (small) | "Open renewals with their status, and buttons to check and to charge" | The page asks for all renewals and hides only the `RN-2` ones (`web/src/App.tsx:36`, `web/src/App.tsx:38`). After step 2 the approved renewal is still in the list, marked Approved.
- `projects/license-renewal-desk/README.md:36` | FALSE (small) | "Each attempt to reach the board or finance, and its answer" | Only the latest 12 are shown (`src/app.ts:121`). Run: 17 calls stored, 12 on screen. From reading only: a call to the board that times out is not recorded, because the record is written after the answer (`src/integrations.ts:19`).
- `projects/security-exception-approval-hub/README.md:34` | FALSE (small) | "Each run step by step, alerts for failed ones, and what was sent to the ticketing system" | Only the latest 8 runs, 3 alerts and 6 tickets are shown (`web/main.tsx:273`, `:260`, `:300`). The sample data starts with 10 runs, and the page showed 8.
- `projects/shared-drive-move-desk/README.md:31` | FALSE | "Each folder with its old and new access, and a choice where people would gain access" | Only the site and the folders with their own access list are shown (`apps-script/Permissions.gs:53`). The page listed the site and 3 folders; `/Open claims` and `/Training` were not there.
- `projects/flagged-note-triage/README.md:42` | FALSE | "code writes the sentence from the transcript" | True for the dose and the missing order only. For a wrong side the code swaps left and right in the note's own sentence, for a denied symptom it changes "Denies" to "Reports", and for an exam it writes the fixed line "Not examined at this visit." (`src/lib/server/rewrite.ts:34` to `:36`). Run on the sample notes: the same.

VAGUE

- `projects/shared-drive-move-desk/README.md:39` | VAGUE | "A file changed at the source after it was copied, with its size unchanged, is missed" | This reads as if a change of size is caught. The check compares with the stored inventory, not the live source (`apps-script/Verify.gs:40`), so a later change of size is missed too until the inventory is taken again. From reading, not run.
- `projects/medallion-merge-sync-dashboard/README.md:11` | VAGUE | "combines them into one table per client and month" | Reads as many tables. It is one table, `gold_client_month`, with a row for each client and month.
- `projects/delivery-integration-webhook-console/README.md:22` | VAGUE (minor) | "a signed event reaches the customer side" | "Signed event" is not explained before the reader meets it. The result itself is right.

## What the check should have caught

Nothing in `check.py` failed to do what it is written to do; these are rules it could add.

- Table rows that start with "Each" or "Every" (or say "Open") while the view cuts the list with `.slice(0, n)` or `LIMIT n`: license-renewal-desk:36 and security-exception-approval-hub:34. "each" is not in its word list for rows.
- A sentence with "stays" or "until" about a stop or restart, in a project whose start-up code has `DROP TABLE` or a seed call: license-renewal-desk:43. Its line in `docs/claims.md` says "read the code", so lines that were only read could be printed for a person to run.
- The other three (license-renewal-desk:34, shared-drive-move-desk:31, flagged-note-triage:42) need a reader.

Minutes spent: about 8.
