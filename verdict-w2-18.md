BACK 13

3 of 10 projects have no false line (delivery-commitment-board, devops-roadmap-reliability-desk, turnover-task-api-flask-graphql). A browser was used, but only against each app started locally from this commit with its Run it commands: this session's network refuses all ten live addresses. So for the live address: Try it not walked, for all ten.

Branch `claude/readme-w2-18-5xjkwp` at 9cd71039ef9a4bf4558ba25b91b041cdd6bef5c3. Scope is right: ten projects, only README.md and docs/claims.md changed.

| project | false lines | vague lines | Try it (live / local copy) | check |
|---|---|---|---|---|
| ai-detection-response-desk | 2 | 1 | not walked / ok | pictures missing |
| ai-factory-pursuit-desk | 1 | 2 | not walked / fails at step 5 | pictures missing |
| delivery-commitment-board | 0 | 0 | not walked / ok | pictures missing |
| devops-roadmap-reliability-desk | 0 | 0 | not walked / ok | pictures missing |
| petition-integrity-desk | 3 | 0 | not walked / ok | pictures missing |
| plant-security-readiness-desk | 1 | 0 | not walked / ok | pictures missing |
| soc-case-api-workbench | 1 | 1 | not walked / ok | pictures missing |
| support-floor-copilot | 1 | 0 | not walked / ok | pictures missing |
| tracking-error-budget-desk | 4 | 2 | not walked / ok | pictures missing |
| turnover-task-api-flask-graphql | 0 | 2 | not walked / ok | pictures missing |

"Pictures missing": check.py reports that `docs/main.webp` and `docs/after.webp` do not exist, in every project. Its only other faults were `address` faults on hosts this session cannot reach, so the addresses are unchecked, not proven bad. Word counts are 830 to 900.

## Findings

FALSE

- projects/ai-detection-response-desk/README.md:40 | FALSE | "It must be valid JSON and cite at least one fact that code found, or it is ignored." | A valid JSON reply whose citation is a list inside the list, `{"verdict":"benign","cite":[["I1"]],"reason":"x"}`, is not ignored: `c in fact_ids` raises TypeError and /api/triage answers 500 (src/aidr/triage.py:50, run with a stand-in gateway). Name the limit, or fix the code.
- projects/ai-detection-response-desk/README.md:91 | FALSE | "only an alert you open is sent" | The page opens A01 itself on load, with the box ticked by default, and sends it. One gateway call was logged before any click (src/aidr/static/index.html:144, box at :66).
- projects/ai-factory-pursuit-desk/README.md:25 | FALSE | "Set **Modules** back to 3." | This leaves out pressing **Update terms** again. Done as written, the server still has 6 modules, so step 5 (line 26) answers "Fix the deal first. The site's 48 MW holds 5 modules, not 6" instead of a brief with its writer and check (src/pursuitdesk/api.py:75). With **Update terms** pressed, step 5 works.
- projects/petition-integrity-desk/README.md:41 | FALSE | "If the identity check is down, eligible signers are held and a reviewer cannot approve them yet." | Suspected takeovers are tested before the outage, and only entries held for `vendor_down` are blocked. Start over, vendor offline, Run launch night, **Approve** on the first row: verified went from 0 to 1 while the check was down (src/desk/engine.py:96-99 and :141).
- projects/petition-integrity-desk/README.md:87 | FALSE | "request limit, age on 7 November 2028, citizenship, state, duplicate, takeover, outage, identity score, typing speed, disposable email, shared device" | There are two identity score checks. The low one refuses, where the list puts it. The "not confident" one holds, and runs last, after shared device (src/desk/engine.py:108-109). Score 0.7 with 1 second of typing gives `bot_speed`, not `low_confidence`.
- projects/petition-integrity-desk/README.md:90 | FALSE | "one desk holds up to 1,500 entries" | The limit is tested only when someone signs. Reviews add entries past it: a full desk with three approvals held 1,503 (src/desk/engine.py:117; review() has no such test).
- projects/plant-security-readiness-desk/README.md:33 | FALSE | "Eight sample links checked against the standard, each with the reason and a fix" | Three of the eight (safety alarms, work orders, staff sign-in) read "Meets standard" with an empty cell. Only the five broken ones have a reason and a fix (src/plantsec/static/app.js:45). docs/claims.md repeats the sentence; its check only counted the rows.
- projects/soc-case-api-workbench/README.md:90 | FALSE | "It compares field names, types and required fields" | `required` is read only for newly added request fields. Making the existing optional field `title` of CaseRequest required breaks callers, and diff() returned no finding (src/socapi/contract.py, diff(): fields already in the old model are skipped).
- projects/support-floor-copilot/README.md:43 | FALSE | "It takes no one off phones if fewer than three would stay" | Two proposals of one interval are each tested alone, and approving both goes below three. In the page, chat surge, all on Ask: approve Ravi at 10:15 and Joan at 11:30, leave the rest, then at 11:45 approve "Move Ines B. from Phone to Chat" and "Move Zoe M. from Phone to Email". Phone shows "2 agents now", nobody is sick, and its wait rises to 7.5 minutes against a target of 2 (src/support_floor_copilot/agent.py:150-152 tests the plan; the approval branch near :240 does not test again). The claims.md run of 120 random shifts missed it.
- projects/tracking-error-budget-desk/README.md:31 | FALSE | "Banner | Whether an alert is firing, and how fast the budget burns" | The banner reads only page alerts of the conversion API (src/desk/static/index.html:45-49). After the rollback it says "No page is firing" and gives no burn rate, while the Attribution worker still has a ticket alert.
- projects/tracking-error-budget-desk/README.md:34 | FALSE | "**On call: choose what to do** | Three actions, the log lines and the database connections behind the problem" | The log lines and the connections are in the error chart part, not in this one (src/desk/static/index.html:28-31). Move them to line 33.
- projects/tracking-error-budget-desk/README.md:39 | FALSE | "at 5% errors the alert comes after 18 minutes, and at a total outage after one" | True only for the two services with a 99.9% target. Run with firing(), first page at 5% / total outage: click redirect 9 / 1 minutes, attribution worker 217 / 5, reporting API none within 1,500 minutes / 9. Name the target.
- projects/tracking-error-budget-desk/README.md:40 | FALSE | "A firing alert or a spent budget gives "HOLD"" | Only a page alert does. A ticket alert gives "CAUTION" (src/desk/slo.py:71-79). The opening screen shows it: Attribution worker, alert "ticket", 42% left, CAUTION.

VAGUE

- projects/ai-detection-response-desk/README.md:24 | VAGUE | "Press **Release** to go on." | The stopped run does not go on. The page stays at "Stopped by the kill switch after 4 of 15 alerts" until **Run all alerts** is pressed again.
- projects/ai-factory-pursuit-desk/README.md:42 | VAGUE | "Code compares each number with the deal sheet." | It compares digits only; a figure written as a word is not seen (src/pursuitdesk/ai.py:43). The limit is not named.
- projects/ai-factory-pursuit-desk/README.md:93 | VAGUE | "a recorded point can be overwritten but not removed" | True only through the API. In the page a recorded point leaves the **Element** list and cannot be chosen again (src/pursuitdesk/web/app.js:57).
- projects/soc-case-api-workbench/README.md:95 | VAGUE | "the export and token endpoints that appear in the sample briefs" | The search endpoint of the sample briefs, `GET /api/v1/alerts?q=`, is not built either and is not named (src/socapi/data.py:72).
- projects/tracking-error-budget-desk/README.md:44 | VAGUE | "The desk after the rollback: no alert" | The conversion API has no alert. The Attribution worker still shows "ticket".
- projects/tracking-error-budget-desk/README.md:83 | VAGUE | "With the app running, a pipeline step can ask for the answer" | The app holds the first terminal, and the second needs `source .venv/bin/activate` first. Not said.
- projects/turnover-task-api-flask-graphql/README.md:41 | VAGUE | "the title must not be empty" | A `null` title passes and is shown as "None" (src/turnover_api/triage.py:37).
- projects/turnover-task-api-flask-graphql/README.md:92 | VAGUE | "The text you type in triage is sent to that gateway." | With `LLM_GATEWAY_URL` unset, as in the printed commands, the text goes to a default outside gateway in the code (src/turnover_api/triage.py:15). A reader who runs it at home should be told.

Whole batch, not counted as false lines: both picture links of every README are broken at this commit. claims.md calls them pending. No picture could be reviewed, so size, width and match with the text are open for all ten.

First three lines: a person who is not an engineer can follow them in all ten.

## What was run

- `pip install -e ".[dev]"` and pytest, all ten pass: 19, 9, 13, 39, 8, 9, 11, 14, 16 and 19 tests in the order of the table. delivery-commitment-board also ran with PostgreSQL 16: `npm ci`, `npm test` (2 passed) and `npm run build`.
- Chromium, a fresh session per app, every Try it step. Model replies were not seen from a real model; a local stand-in gateway was used for two apps (ai-detection-response-desk and turnover-task-api-flask-graphql).

## What the check should have caught

- "alert" with HOLD (tracking :40): compare quoted labels in a claim with the branches that return them. The claims.md line said "read each reason" and still passed; ask for the output, not the act.
- "each" and "no one" in table rows and bold claims (plant :33, support :43): neither is in the word list. Add both, plus "only" (ai-detection :91).
- A computed number that holds for one setting (tracking :39): when claims.md names one service or input, the README sentence should name it too.
- Limits such as "up to 1,500" (petition :90): ask for a claims.md line that tried to pass the limit by every route that writes.
- Try it steps that change a field after a submit without a second button (ai-factory :25): flag a step that ends with "Set ... to ..." and no "press".
- A part's row that names things from another part (tracking :34): cannot be found by text search alone; the reviewer has to look at the screen.

Minutes spent: about 11.
