# Claims

- "The plan is made by rules alone." | src/actp/plan.py:32 | pytest; live page planned without a model call
- "Each story scores four times its impact and risk points plus twice its scope points." | src/actp/plan.py:13 | live page scores 46 and 44
- "The model sets no score, hours or gap." | src/actp/plan.py:154 | code read: clarify builds the plan by rules
- "Deferred work is named." | src/actp/plan.py:88 | live page tradeoffs list
- "Each deferred story lists the hours it needed, the hours left and its open gaps." | src/actp/plan.py:91 | live page
- "A model question is checked against its quote." | src/actp/llm.py:82 | live page: a proposal rejected for a quote not in the scope
- "The quote text must appear in the scope, the owner must be Product or Engineering, and digits in the question must appear in the quote." | src/actp/llm.py:82 | code read; pytest
- "A model summary may not add numbers." | src/actp/llm.py:126 | pytest; code read of grounded
- "Its digit groups must all appear in the computed facts." | src/actp/llm.py:126 | code read
- "up to 8,000 characters and 30 stories." | src/actp/api.py:17 | code read; parser.py limit
- "Extra criteria past 20 in a story are dropped." | src/actp/parser.py:94 | code read
- "The web app writes no file." | src/actp/api.py:14 | code read: state in a module dict

## Not run

- none of the Try it steps were skipped; all were run on the live address.

## Pictures

- pending

## Unsure

- none
