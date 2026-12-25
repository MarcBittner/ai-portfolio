# Claims checked for README.md

- "Its score is 100." | src/gar/account.py:42 | browser: Summit Health score 100
- "The score falls from 55 to 35." | src/gar/health.py:68 | browser: changed spend 300 to 100 and pressed Re-check: 55 at risk became 35 watch
- "Code sets the score and the checklist." | src/gar/account.py:42 | review() with a stubbed model and without: both scored 100
- "A model's ticket theme needs a quote." | src/gar/llm.py:81 | stubbed reply with quote "after" was accepted; pytest rejects an invented quote and an unsupported theme
- "A drafted message with a new number is replaced." | src/gar/llm.py:100 | stubbed drafts with 3, 73 and 99 gave the template; a draft with swapped numbers was kept
- "The rules' misses are shown." | src/gar/evaluate.py:9 | browser Eval tab: 7 of 9 ticket themes, missed T-202 and T-302
- "A model is asked about at most two unmatched tickets per review." | src/gar/account.py:6 | read of MODEL_TICKET_CAP

## Not run

- The live address: this session's network refuses hosts of that kind, so the steps were run on a local server.
- A real model gateway: none here. The model path was run with a stubbed gateway call.

## Pictures

pending

## Unsure

none
