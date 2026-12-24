BACK 4

Eight of the ten projects have no false line. A browser was used (Chromium), but only on local copies: the network here refuses the live addresses, so "Try it not walked" holds for all ten live apps. Every Try it step was done as written on an app started from the branch (commit 5664256c).

| Project | False lines | Vague lines | Try it, live address | Try it, local copy | check (`--no-net`) |
|---|---|---|---|---|---|
| agent-platform-cloud-variants | 0 | 1 | not walked | ok | 2 faults: pictures missing |
| cleanroom-bas-qualification-desk | 0 | 0 | not walked | ok | 2 faults: pictures missing |
| deal-score-evidence-desk | 0 | 2 | not walked | ok | 2 faults: pictures missing |
| energy-billing-cycle-desk | 0 | 1 | not walked | ok | 2 faults: pictures missing |
| grc-engagement-desk | 0 | 0 | not walked | ok | 2 faults: pictures missing |
| hybrid-storage-presales-desk | 1 | 1 | not walked | step 2 shows another number | 2 faults: pictures missing |
| identity-lifecycle-runbook-desk | 0 | 0 | not walked | ok | 2 faults: pictures missing |
| people-ops-agent-hub | 3 | 2 | not walked | ok | 2 faults: pictures missing |
| slurm-k8s-fleet-incident-desk | 0 | 0 | not walked | ok | 2 faults: pictures missing |
| territory-quota-cosell-desk | 0 | 2 | not walked | ok | 2 faults: pictures missing |

## Back to the writer: FALSE

- `projects/people-ops-agent-hub/README.md:33` | FALSE | "One webhook creates the employee record, the onboarding plan and five simulated messages" | One webhook writes seven messages: five handoff steps, then the first two reminders (src/peopleops/agents.py:167 and :169). Counted in the outbox on the page and in Python. The project's own docs/claims.md mentions the two extra reminders.
- `projects/people-ops-agent-hub/README.md:38` | FALSE | "Four tools whose answers depend on the role" | Three do. `okr_dashboard` ignores the role (src/peopleops/mcp.py:39) and gave the same answer to all three roles.
- `projects/people-ops-agent-hub/README.md:46` | FALSE | "A worse screening version is blocked." | Nothing is blocked. The comparison returns a verdict that the page shows (src/peopleops/evalm.py:29), and no code acts on it: `/api/screen` still runs `screen-v1` afterwards (src/peopleops/api.py:42). `evaluate.py` only checks that two fixed comparisons point the expected way. Say that a worse version gets the verdict "upgrade blocked", and give as limit that nothing enforces it.
- `projects/hybrid-storage-presales-desk/README.md:23` | FALSE | "The test table shows that restoring 300 TB over the network takes 190 hours" | The test table shows "WAN restore 190.5 h" (src/desk/poc.py:89). The rounded 190 h is in the Risks text of section 3 (src/desk/design.py:68). Write 190.5.

## Back to the writer: VAGUE

- `projects/agent-platform-cloud-variants/README.md:12` | VAGUE | "private clusters, no stored keys, pinned images" | Three technical terms in the first lines. A person who is not an engineer does not learn what goes wrong without them.
- `projects/deal-score-evidence-desk/README.md:66` | VAGUE | "`scoring.py`, with weights and a small logistic fit written in Python" | `scoring.py` holds the weights and the formula; the fit itself is in src/dealdesk/backtest.py:32. Name both files.
- `projects/deal-score-evidence-desk/README.md:90` | VAGUE | "With a model set, the buyer lines of each scored deal go to that gateway." | They also go for the broken record that is never scored: the reader is called before the record checks (src/dealdesk/scoring.py:79). Tried with a stand-in: the lines of OPP-1011 were passed on too. Only the government deal is kept back. A privacy line should say so.
- `projects/energy-billing-cycle-desk/README.md:40` | VAGUE | "the losing request ends in a server error" | Usually true. In eight trials with two runs at once, seven gave one success and one error; in one, both requests got a 500, and the five later runs did too. There were five invoices each time. Say that one or both can fail.
- `projects/hybrid-storage-presales-desk/README.md:25` | VAGUE | "It is signed off, and a written brief appears." | A brief marked "draft, not signed off" already appears at step 3 (src/desk/signoff.py:19). At step 4 its status changes to signed off.
- `projects/people-ops-agent-hub/README.md:13` | VAGUE | "before the newer one may take over" | The newer version is already the default (src/peopleops/agents.py:19, src/peopleops/api.py:38), whatever the comparison says.
- `projects/people-ops-agent-hub/README.md:44` | VAGUE | "The reply must be a JSON object" | An object inside other text, or inside a list, is accepted too (src/peopleops/agents.py:40 to :43). Tried both.
- `projects/territory-quota-cosell-desk/README.md:22` | VAGUE | "The top row shows **Quarterly target** and **Still uncovered** at NT$3.82M." | Reads as if both were NT$3.82M. The target is NT$12.00M.
- `projects/territory-quota-cosell-desk/README.md:54` | VAGUE | "A --> T[Brief templates in two languages]" | The app does not call the brief templates. The rules do (src/territorydesk/rules.py:90), so the arrow should start at the rules.

## Other findings

- **Pictures, all ten:** `docs/main.webp` and `docs/after.webp` are not on the branch, so the two pictures in each README would be broken. Each docs/claims.md says they are pending. I could not compare any picture with its text.
- `projects/agent-platform-cloud-variants/docs/claims.md:11` points to `src/variants/contract.py:296`, but that file has 157 lines. The claim itself is true: 13 rows, 52 cells, all "pass".
- **Live addresses, to check by hand:** for seven projects the README address differs from the one in `scripts/live-urls.json`: cleanroom, deal-score, grc, identity, people-ops and territory have a different host there, and agent-platform is not listed at all. The addresses are the same as in the READMEs before this batch. I could not open any of them.
- **Files changed:** only README.md and docs/claims.md in the ten project folders.

## What was run

- The install and test commands of each Run it block: all pass (15, 13, 11, 12, 6, 10, 12, 27, 8 and 5 tests, in table order). The apps were started with the written start commands on other ports. Python was 3.13; the containers use 3.11 and were not built.
- docs/claims.md: every line was read against the code, and I repeated most of the trials it lists. Apart from the people-ops lines above and the wrong line number, I found no false one.
- Not run: `terraform validate`, the Kustomize builds, the generated PowerShell, `tests/walk.py` of the energy project, and a real model. The address part of the check was off, so badge links are not tested either.

## What the check should have caught

- A docs/claims.md line passes when one of its file:line references is real. It should fail on any reference past the end of the file (contract.py:296).
- "190 hours": the number passes because it is somewhere in the code. For Try it steps, compare the number with what the page shows.
- "five simulated messages" and "Four tools whose answers depend on the role": counts in a table row are accepted if the digit is anywhere in the code. Ask for a claims line for each count in a table row.
- "is blocked" in a bold claim: words such as blocked, refused and stopped could need a claims line that names the code that does the refusing.

Minutes spent: about 7.
