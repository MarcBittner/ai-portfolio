# Claims for review

## Bold claims

- "Code checks the model's draft for text patterns before you see it." | src/territoryplan/ai.py:23 | ran executive_brief with stub drafts: "$5,000", "guarantee" and "will save 60,000 dollars" gave the template; "This cuts your costs." and "We will lower costs." were accepted
- "A failed draft is replaced by a standard template." | src/territoryplan/ai.py:75 | local server without LLM_GATEWAY_URL: brief returned the template with "Model unavailable"; stub drafts that fail a check gave the template
- "The API checks the deal's ticks when you move a stage." | src/territoryplan/api.py:126 | local server: advance on Meridian refused naming the two ticks, accepted after ticking; unticking afterwards left the stage at Implementation
- "The estimate is arithmetic, not a model." | src/territoryplan/plan.py:45 | size call for 40000 units returned 1740 credits and 62600 a year; no model call in the function
- "Customer needs are sorted by keyword rules." | src/territoryplan/needs.py:21 | classify("Great reviews, we love the team.") gave Accuracy, evaluation and trust; an unmatched sentence gave no category

## Numbers

- "Press **Reset sample data**. The top row shows a Q1 target of $420,000, open pipeline at 1.57x the gap against a goal of 3x, and $509,700 of new pipeline to create." | src/territoryplan/plan.py:89 | ran the step on the live address: tiles read $420,000, 1.57x, goal 3x, $509,700
- "With the preset price per credit, the document extraction play shows $192,200 a year." | src/territoryplan/schema.sql:56 | ran the step on the live address: $192,200 a year
- "At $150,000 a year or more, a move into Technical validation or later also needs a Field CTO briefing." | src/territoryplan/plan.py:58 | tests/test_plan.py large deal test passes: 190000 needs the briefing, 90000 does not

## Not run

- Nothing. Try it steps 1 to 5 were run on the live address (the draft came back from a small fallback model); install and tests were run in a copy of the folder.

## Pictures

- pending

## Unsure

- None.
