BACK 8

3 of 10 projects have no false line. A browser was used, but only against local copies of the apps: the network here refuses all ten live addresses, so Try it was not walked on the live demos.

Read: `claude/readme-w2-06-a0n5ol` at 1963e150f47e3a71b765a12e4fbb546494b5a04f. The branch changes 20 files, all of them README.md or docs/claims.md of the ten projects.

| Project | False lines | Vague lines | Try it, live | Try it, local copy | check |
|---|---|---|---|---|---|
| advisory-ai-design-gate | 0 | 0 | Try it not walked | ok | 2 faults: pictures missing |
| net-new-pursuit-review | 0 | 0 | Try it not walked | ok | 2 faults: pictures missing |
| drilling-api-support-desk | 1 | 3 | Try it not walked | ok | 2 faults: pictures missing |
| royalty-answer-desk | 1 | 0 | Try it not walked | ok | 2 faults: pictures missing |
| temporal-memory-graph | 1 | 0 | Try it not walked | ok | 2 faults: pictures missing |
| wave-sorter-control | 1 | 0 | Try it not walked | ok | 2 faults: pictures missing |
| aws-env-promotion-gate | 0 | 1 | Try it not walked | ok | 2 faults: pictures missing |
| drug-cost-driver-marts | 1 | 0 | Try it not walked | ok | 2 faults: pictures missing |
| data-team-priority-desk | 2 | 1 | Try it not walked | ok | 2 faults: pictures missing |
| program-submission-agent | 1 | 0 | Try it not walked | ok | 2 faults: pictures missing |

The check column is `check.py --no-net`. The address check gives no evidence here, because the network blocks the hosts.

## False lines

- `projects/drilling-api-support-desk/README.md:34` | FALSE | "The answers you published, each with a how-to page to copy" | There is one Markdown page that holds all published answers, not one per answer. With two answers published, the screen showed a single "How-to page in Markdown" block (`markdown()` and `render()` in src/apidesk/static/app.js:87-103).
- `projects/royalty-answer-desk/README.md:42` | FALSE | "A language model may only word the answer." | The model also sorts the question when the rules find nothing, and that choice decides which figures are looked up (src/royaltydesk/agent.py:66-71). With a stub model, one question was routed to "payable" by the model; without a model it was refused. README line 94 says this correctly, so the two lines contradict each other.
- `projects/wave-sorter-control/README.md:84` | FALSE | "the app tries each single change to the release order or the flex lane" | It tries at most four: release earliest cutoff first, and open D4 for each of three carriers (src/wavectl/floor.py:180-181). It never tries largest first or closing D4.
- `projects/temporal-memory-graph/README.md:44` | FALSE | "both names must be in the note" | "You" is exempt (src/memgraph/extract.py:128). The suggestion "You lives in Seattle" was accepted for the note "Anna moved to Seattle."
- `projects/drug-cost-driver-marts/README.md:47` | FALSE | "a column without one is treated as an identifier" | True only for a column that is missing from the schema file. A column that is listed there without a tag stops the request: with the tag removed from `zip3`, `/api/fills` answered 500 (src/drugcost/pipeline.py:36). With the whole column entry removed, it was masked.
- `projects/data-team-priority-desk/README.md:33` | FALSE | "suggests the smallest kind of fix" | The fix is a fixed lookup by the kind of request (src/priodesk/plan.py:4-9 and 20-21). Nothing compares sizes. "suggests a kind of fix" would be true.
- `projects/data-team-priority-desk/README.md:42` | FALSE (small) | "They look at keys, allowed values and links between tables, not at whether a source number is right" | One of the fifteen checks does compare source numbers: it fails when more skill checks were passed than taken (dbt/tests/passed_not_above_taken.sql:1).
- `projects/program-submission-agent/README.md:37` | FALSE (small) | "Quote, refer and decline come from code that names a guideline." | A quote names none. Its reason has `rule: None` and reads "No guideline blocks Harbor Ridge Machine Works." (src/submission_agent/agent.py:97). Only refer and decline name one.

## Vague lines

- `projects/drilling-api-support-desk/README.md:9` | VAGUE | "A developer builds an app on a drilling data API" | A reader who is not an engineer does not know what an API is, and this is the opening sentence. The first lines of the other nine are clear.
- `projects/drilling-api-support-desk/README.md:41` | VAGUE | "The request alone cannot show that its first row is the oldest one." | Hard to follow. The point is that the request does not show what the developer wanted.
- `projects/drilling-api-support-desk/README.md:87` | VAGUE | "an unknown well" | The test for this sends a request with no well at all (tests/test_desk.py:34-37). Say "a missing well".
- `projects/aws-env-promotion-gate/README.md:89` | VAGUE | "The page says what would happen, and no command runs." | No command runs, but the log on the page reads as if one had: "terraform apply (dev): done" (src/envgate/gate.py:70).
- `projects/data-team-priority-desk/README.md:72` | VAGUE | "the app does not work without it" | Without the data file the page still opens and the sprint plan still answers 200. `/health`, `/api/risks` and `/api/definitions` answer 500.

## Pictures

All ten READMEs link `docs/main.webp` and `docs/after.webp`, and none of the 20 files is on the branch. docs/claims.md says they come later. The links are dead until then, and the pictures and their descriptions have not been reviewed. They are not counted as false lines.

## What was run

- Tests, on Python 3.13: all pass in all ten projects, except one skipped test in drug-cost-driver-marts, which needs Airflow. The two web builds, royalty-answer-desk and wave-sorter-control, also pass.
- Every Try it step was done as written in Chromium with a fresh session, on local copies. All names and results matched.
- Not run: the `docker run postgres:15` lines, because Docker does not run here. A local PostgreSQL 16 was used for royalty-answer-desk and temporal-memory-graph.

## What the check should have caught

- "only", "each", "both" and "smallest" act as absolute words, but are not on the check's list. They carry five of the eight false lines (drilling 34, royalty 42, wave 84, temporal 44, data-team 33).
- The check asks for a claims line only when a bold bullet's own bold sentence, or a table cell, has an absolute word. Most of these false lines are plain sentences after the bold one. Ask for a claims line for each sentence there that says what the code must, may or does by default.
- Royalty 42 and 94 contradict each other. The check could flag "model may only" when the code has more than one model prompt.
- A bold bullet that says every outcome names a rule could be tested against `rule: None` in the code (program 37).

Minutes spent: 7
