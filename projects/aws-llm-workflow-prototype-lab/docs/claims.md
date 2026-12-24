# Claims checked for the README

- "Code does the counting." | src/awslab/workflow.py:76 | Ran the production version: 86 urgent. The prompt in src/awslab/llm.py holds only the code-written sentence
- "Numbers in a model briefing are checked." | src/awslab/llm.py:60 | Local test endpoint wrote "There are 777": rejected with the reason shown. Swapping the counts 86 and 6 passed, and "Ninety-nine" passed, so the README says so
- "Site names are checked too." | src/awslab/llm.py:69 | Read the rule: it compares only the five known sites
- "The briefing has a fallback." | src/awslab/api.py:39 | Ran with no endpoint and with a rejected text: both showed the code-written briefing with its label
- "It stops at report R017, and 223 reports are left unprocessed." | src/awslab/static/index.html:35 | Pressed the button in the local app
- "It processes 234 reports, retries 3 after a throttle, and sets 6 bad ones aside by id." | src/awslab/workflow.py:65 | Pressed the button in the local app
- "It finds 86 that need action now." | src/awslab/workflow.py:79 | Same run
- "Handling one report twice leaves one row." | src/awslab/cloud.py:24 | Called handle twice for one report: one item and one SQL row
- "A report throttled on each of its three attempts would be dropped without reaching the dead-letter queue." | src/awslab/workflow.py:71 | Forced one report to be throttled each time: 233 stored, 6 set aside, 240 total

## Not run

- The live address: blocked by the network here. Steps 1 to 4 were done on the app running locally, with no model and with a local test endpoint.
- A briefing from a real language model.

## Pictures

Pending: `docs/main.webp` and `docs/after.webp`.

## Unsure

None.
