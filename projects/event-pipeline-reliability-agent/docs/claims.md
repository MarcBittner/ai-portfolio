# Claims and where they come from

- "Code picks the cause and the action." | src/pipewatch/agent.py:172 | investigated all seven incidents with no model set
- "Queries, tests and thresholds are code and runbook files." | src/pipewatch/skills.py:44 | read threshold()
- "Limit: some thresholds are written in the code, not in the runbooks." | src/pipewatch/agent.py:245 | read the 0.15 and 2.0 literals
- "A model summary is checked before it is shown." | src/pipewatch/narrate.py:45 | stubbed replies went through check()
- "It is rejected if it cites no evidence step, cites a missing one as a single id in brackets, does not contain the cause value as text, or has a number the check reads and cannot find." | src/pipewatch/narrate.py:45 | each of the four was rejected with its reason
- "Limit: 2 and 3 always pass, digits right after a letter or a dot are not read, the meaning is not checked, a number written as words passes, and a reply whose content is not text can end in a server error." | src/pipewatch/narrate.py:53 | "is not the cause" and "ninety percent" passed; a reply of None raised TypeError
- "A model query's grouping and filters must use known columns." | src/pipewatch/query.py:44 | stubbed group_by ssn fell back to keywords
- "An unknown column there is rejected, and a keyword translator writes the query instead." | src/pipewatch/narrate.py:107 | same run
- "Limit: the column to average is not checked, and keys it does not know are dropped without a word." | src/pipewatch/query.py:44 | a reply with an extra key was accepted
- "A change waits for approval." | src/pipewatch/api.py:145 | approved in Chromium; a second approve gave 409
- "A proposal stays pending until someone presses a button, and a failed policy check blocks approval." | src/pipewatch/api.py:142 | read _decide
- "Limit: there is no sign in, and approval changes nothing real." | src/pipewatch/api.py:144 | status read executed (simulated)
- "The agent is scored on incidents with a known answer." | src/pipewatch/evaluate.py:19 | ran evaluate.run()
- "It gets all five scores right on 56 of them." | src/pipewatch/evaluate.py:37 | overall 1.0 on each of five metrics, n 56
- "Limit: they are generated with one fault each, and other seeds can miss." | src/pipewatch/events.py:131 | seeds 8 to 999 in steps of 7 had 2 misses
- "Accuracy of the agent over 56 generated incidents" | src/pipewatch/evaluate.py:14 | the Eval tab showed 56
- "Under Proposed action, press Approve." | src/pipewatch/static/index.html:204 | pressed in Chromium
- "Paging: from how fast the error budget burns." | src/pipewatch/agent.py:145 | read _page
- "A confirmed alert pages at 8 times or more, and opens a ticket from 2 times." | src/pipewatch/skills/alert-triage.md:15 | read page_burn and ticket_burn
- "The server keeps up to 200 investigations and the audit entries in memory." | src/pipewatch/api.py:20 | read MAX_INVESTIGATIONS
- "With a model set, evidence or your question is sent to it with your address as a header." | src/pipewatch/llm.py:30 | read chat() and _visitor
- "The incidents: a 60-minute window, 40 minutes of baseline, then faults in the last 20, shorter for the false alarm." | src/pipewatch/events.py:14 | read BASE_END and WINDOW_END

## Not run

- The Try it steps on the live address: this session's network refuses that host. All five were run in Chromium against a local server with no model set.
- A real model: none is reachable here. Model replies were stubbed.

## Pictures

- Pending. docs/main.webp and docs/after.webp are added later.

## Unsure

- None.
