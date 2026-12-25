# Claims

- "A model is used only if you tick the box, to word an answer or the case." | src/search_eval/agent.py:62 | read ask() and case(): use_llm false returns early
- "It must cite a retrieved source, and its digits are compared with those in the cited sources." | src/search_eval/agent.py:30 | read check_answer(); tests pass
- "The check looks for one word of the winner's name and for some unexpected figures." | src/search_eval/agent.py:106 | read case()
- "If none fits, the best score is still named." | src/search_eval/metrics.py:121 | read benchmark(): pool = feasible or rows
- "A trial setup is ready only when five checks pass." | src/search_eval/poc.py:60 | read validate(); live page listed five
- "Scores the four backends on one customer's recorded questions" | src/search_eval/metrics.py:103 | live page
- "The keyword index is recommended with a margin of 0.042 over the semantic one." | src/search_eval/metrics.py:123 | live page
- "shown when the margin over the runner-up is under 0.06, which happens for all three customers here." | src/search_eval/static/index.html:78 | live page: 0.059, 0.042, 0.036
- "Press **5. Show the eval** for the gate and the numbers over all fifteen questions." | src/search_eval/evaluate.py:126 | live page

## Not run

None of the five Try it steps were skipped: all were run on the live address with Chromium. Tests (21 passed) ran here; see setup, eval and serve below in the report.

## Pictures

Pending.

## Unsure

Nothing.
- "Answers one recorded question from what the backend retrieves, which can be nothing" | src/search_eval/agent.py:47 | second reader: SERP proxy retrieved nothing for devdocs q3
