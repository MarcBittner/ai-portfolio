# Claims

- "Costs and checks come from plain functions." | src/aws_design_tradeoff_planner/api.py:74 | read the summary route: the plan is built without a model, then its facts are sent
- "The recommendation does too, and the summary model is handed facts built by them." | src/aws_design_tradeoff_planner/core.py:216 | ran the planner with no gateway: same verdict on repeat runs
- "Limit: the summary ignores model gap filling, so it can describe a different plan from the one on screen." | src/aws_design_tradeoff_planner/api.py:74 | read the summary route: it calls the plan with no model values
- "A new number throws the summary away." | src/aws_design_tradeoff_planner/api.py:80 | stub gateway replied "Costs 7 dollars": source template
- "Digit numbers in the reply are compared with those in the facts, and a stranger shows the template." | src/aws_design_tradeoff_planner/core.py:274 | stub replied "Costs 7 dollars": source template
- "Limit: "seven" passes, and so does "$15 million" when the facts hold 15 minutes." | src/aws_design_tradeoff_planner/core.py:274 | stub replied in words: shown as model text; verify_numbers("Costs $15 million", "15 min") returned nothing
- "A model gap value has to match a number in your brief." | src/aws_design_tradeoff_planner/core.py:99 | test_model_value_is_kept_only_when_written_in_the_brief passes
- "Limit: commas are stripped first, and nothing checks that the model put it in the right field, so "2 hours" can be read as 2 minutes." | src/aws_design_tradeoff_planner/core.py:99 | stub returned {"rto_min": 2} for "down for 2 hours tops": kept
- "Each requirement says where it came from." | src/aws_design_tradeoff_planner/core.py:90 | read merge; page shows a tag per field
- "Limit: editing a field drops model values, and "stated" means a text pattern matched." | src/aws_design_tradeoff_planner/core.py:80 | posted "we do not have to survive losing a region": region_survival true, source stated
- ""We do not have to survive losing a region" is read as needing it." | src/aws_design_tradeoff_planner/core.py:80 | same run
- "The single region design beside it fails four checks." | src/aws_design_tradeoff_planner/core.py:165 | live page step 1: four crosses on Containers, one region, 3 zones
- "The recommendation is "Serverless, one region" at $129 a month." | src/aws_design_tradeoff_planner/core.py:137 | live page step 3
- "Shows the stack, monthly cost lines and checks of two of the four reference designs" | src/aws_design_tradeoff_planner/core.py:102 | read DESIGNS and plan

## Not run

- Step 2 was run in two parts: unticking the box on the live page (the recommendation stayed), and both edits through the planner function on the local code (it moved to containers). The two edits were not typed together in the browser.

## Pictures

pending

## Unsure

none
