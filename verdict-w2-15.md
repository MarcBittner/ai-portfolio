BACK 11

3 of the 10 projects have no false line. A browser was used, on local copies only: the live addresses are refused by this network, so no live app was walked.

Read: branch `claude/readme-batch-w2-15-jc67nt` at 2509f663d8ab0d180c6ffa9c01964b1630a8022c. The batch changes ten folders, and in each only `README.md` and `docs/claims.md`.

| Project | False lines | Vague lines | Try it | check |
|---|---|---|---|---|
| agent-token-spend-chargeback-mcp | 3 | 0 | Try it not walked (local copy: ok) | pictures |
| ai-platform-decision-ledger | 1 | 1 | Try it not walked (local copy: ok) | pictures |
| claims-model-drift-desk | 1 | 0 | Try it not walked (local copy: ok) | pictures |
| conditional-access-change-gate | 2 | 1 | Try it not walked (local copy: ok) | pictures |
| consolidation-lineage-desk | 0 | 0 | Try it not walked (local copy: ok) | pictures |
| dealer-prequal-desk | 0 | 1 | Try it not walked (local copy: ok) | pictures |
| drone-radar-field-test-desk | 1 | 1 | Try it not walked (local copy: ok) | pictures |
| lab-order-interface-desk | 0 | 0 | Try it not walked (local copy: ok) | pictures |
| monitor-gated-releases | 1 | 0 | Try it not walked (local copy: ok) | pictures |
| release-change-options-desk | 2 | 2 | Try it not walked (local copy: ok) | pictures |

- "pictures" means the only faults were that `docs/main.webp` and `docs/after.webp` do not exist. check.py also reported every web address as unreachable. This network refuses them, so that says nothing about the addresses.
- "local copy: ok" means every numbered step was done in Chromium with a fresh session, and the names and results matched the text.

## FALSE

1. `projects/agent-token-spend-chargeback-mcp/README.md:37` | FALSE | "The raw request and response behind the last click" | After **Finance approves** or **Procurement approves** the box shows a `get_budget_status` call made with the agent's token, not the approval, because the page reloads the budgets straight after (src/tokenledger/static/index.html:51 and :44). **Show log + verify chain** and **Tamper with entry** do not change the box at all (:53, :56). True wording: "the last MCP call the page made".
2. `projects/agent-token-spend-chargeback-mcp/README.md:45` | FALSE | "A reason with an email address or a card number is refused." | Tested: "4111 1111 1111 1111 12/27", "4111 1111 1111 1111 123" and "order 77 4111 1111 1111 1111" all pass. The pattern takes up to 19 digits in one run, so digits next to the card number spoil the Luhn check (src/tokenledger/service.py:16 and :28). Double spaces pass too. The line names only dots and names as gaps.
3. `projects/agent-token-spend-chargeback-mcp/README.md:91` | FALSE | "permission and filter refusals are logged" | `tools/list` without a token is refused as "unauthorized" and writes no entry (src/tokenledger/mcp.py:53-55). Refused tool calls are logged. Say "refused tool calls".
4. `projects/ai-platform-decision-ledger/README.md:42` | FALSE | "The record repeats the numbers on the screen. ... The record leaves out the weight and the five raw scores." | It also leaves out the load, the four-quarter growth table and whether the target is met (src/ledger/core.py:173-174 against src/ledger/ui.py:47-48). When 40 spares are not enough, the screen says "target NOT met" while the record says "plus 40 spare to hold the SLO". Tested with 400 requests a second, availability 0.7 and target 0.9999.
5. `projects/claims-model-drift-desk/README.md:36` | FALSE | "Each action and most refusals, with name and time" | Two of the seven refusals in the code are logged: the wrong fix and the trainer approving their own model (src/claimdrift/store.py:112 and :140). Not logged: no name (twice), month already closed, no challenger waiting, challenger not better (:107, :110, :136, :138, :143).
6. `projects/conditional-access-change-gate/README.md:57` | FALSE | "A --> R[Terraform and Graph request as text]" | The app does not make this text. The rollout code does (src/access_gate/store.py:86-87), and `app.py` never calls either function. The arrow should start at S.
7. `projects/conditional-access-change-gate/README.md:85` | FALSE | "a test fails if it differs from that output" | The test only checks that each generated rule is contained in the file (tests/test_app.py:116). With a line added by hand to `terraform/policies.tf` it still passed. Say "fails if one of the three rules is missing or changed".
8. `projects/drone-radar-field-test-desk/README.md:25` | FALSE | "to see the requirements and the flights that test them" | Every flight in the export verifies REQ-1 only. The other four requirements have no flight (src/radardesk/analysis.py:214-217). Say "the flights that test the first one".
9. `projects/monitor-gated-releases/README.md:42` | FALSE | "It needs an approver's name and a database restore test from the last 30 days." | Only `call-routing` has a restore test. For the other three services the value is empty and the rule is skipped (src/releasegate/engine.py:42 and :92). `account-web` went to production with a name alone. The same sentence idea is in `docs/claims.md`, tested there on call-routing only.
10. `projects/release-change-options-desk/README.md:33` | FALSE | "Three ways out, each with dates, estimate at completion, change order and margin" | With no box ticked, or only the supervisor dashboard, the third card has no dates or money, only "No lower priority work sits in a release that slips, so nothing can move." (src/changedesk/static/index.html:136, src/changedesk/plan.py:210).
11. `projects/release-change-options-desk/README.md:86` | FALSE | "Week counts are removed." | They are removed from the change only. For **Add a contractor** the model receives "The contractor adds 40 hours a week after 2 weeks to learn the system." (src/changedesk/memo.py:65 and :68, src/changedesk/plan.py:204-205).

## VAGUE

- `projects/ai-platform-decision-ledger/README.md:11` | VAGUE | "writes the decision down so others can check it later" | Nothing is saved (README line 87 says so). The user has to copy the text. Say "writes it up as text to copy".
- `projects/conditional-access-change-gate/README.md:41` | VAGUE | "the names are chosen on screen" | Only the approver is chosen. The first name is always eng01 (src/access_gate/static/app.js:38).
- `projects/dealer-prequal-desk/README.md:20` | VAGUE | "A deal with offers from three lending programs" | The deal in Try it gets two offers and one refusal. The seeded deal of Casey Holloway may show three. Match the text to the picture once it is taken.
- `projects/drone-radar-field-test-desk/README.md:39` | VAGUE | "One changed input moves the comparison and the flight verdicts together." | True for drone speed, warning time and keep-out distance. Vehicle power, for example, changes the comparison only (src/radardesk/analysis.py:63). Name the three inputs.
- `projects/release-change-options-desk/README.md:42` | VAGUE | "A figure that is not in the plan ... blocks it." | Only figures in digits. "This saves fifty thousand dollars." passed (src/changedesk/memo.py:17 and :53). Line 40 names this gap for the opening, this line does not.
- `projects/release-change-options-desk/README.md:43` | VAGUE | "The template reads less naturally." | An opinion that nothing in the code shows. Delete it.

## Other findings

- All ten: both pictures are missing, so every README shows two broken images until they are added. The pictures could not be reviewed.
- The first three lines are understandable for a non-engineer in all ten.

## What was run

- The Run it commands of all ten, on Python 3.13, Node 22 and PostgreSQL 16, with changed port numbers so the apps could run side by side. All tests passed: 12, 7, 7, 12, 10, 13, 13, 7, 17 and 10 in table order, plus 2 and 3 Vitest tests. The Docker images were not built.
- `docs/claims.md`: each line's code reference was read, and the main results were repeated. Held up: six syncs sent together (one published, five refused), the one dollar change to October, one payment with only the lock or only the unique key, the overflow from 515 replicas, and the lab desk refusing each fix that does not fit.
- Not run: the model opening through a real or stand-in gateway. Its checks were called directly instead.

## What the check should have caught

- "most", "both" and "each" in a table row or claim need a claims line too (false lines 5 and 10).
- A claim that a test fails when a file differs: look for an equality check in that test, not `in` (false line 7).
- An arrow between two code parts in the diagram: ask for the file and line of the call (false line 6).
- A rule stated for all items while the data gives the field to one of them: ask for a run on each item (false line 9).
- A claim about refused input: ask for at least three refused and three near-miss inputs (false line 2).

Minutes spent: about 9.
