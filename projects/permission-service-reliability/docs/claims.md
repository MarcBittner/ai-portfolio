# Claims

- "Code decides the cause." | src/permrel/agent.py:172 | live page button 1: conclusion lists only the passed checks
- "Six tests read metrics, logs, deploy events and config." | src/permrel/agent.py:157 | `./run.sh demo` and `./run.sh eval` (PASS)
- "Without a clear winner it escalates." | src/permrel/agent.py:182 | eval: 6 weak cases all escalated
- "If an alert has fired and no explanation is confirmed, or the two best score the same, the answer is to hand it to a person." | src/permrel/agent.py:181 | read the code; eval escalate 6/6 (a tie was not produced by any input)
- "The later change decides between a deploy and a config edit." | src/permrel/agent.py:47 | eval: config drift with coincidental deploys 13/13; a config edit dated after the drop was also blamed
- "A change needs a recorded approval." | src/permrel/api.py:132 | live page button 2: "Refused (HTTP 409)" before approval
- "Execute is refused without one, and an action with a failed pre-check cannot be approved." | src/permrel/api.py:118 | live page button 4: approval refused by the datastore p99 check
- "A model writes only the handoff summary." | src/permrel/explain.py:55 | read the code: only the summary text comes from the model
- "The check drops commas, then throws away a reply with a group of digits that is not in the computed text." | src/permrel/explain.py:20 | fake reply "Down 731." was thrown away; "08:15Z" for 15:08Z was accepted
- "Six kinds of incident." | src/permrel/telemetry.py:20 | `./run.sh demo` lists six
- "Approvals and audit entries live in memory, for the 300 most recent sessions." | src/permrel/api.py:19 | read the code
- "Two regions, with series over 120 minutes, logs, traces, deploy events and a comparison of declared and live config." | src/permrel/telemetry.py:20 | read the code
- "The console marks a page when the burn rate reaches 14.4 on both the last 5 minutes and the last hour." | src/permrel/slo.py:26 | read the code

## Not run

- Docker image: not built.

## Pictures

- pending

## Unsure

- none
