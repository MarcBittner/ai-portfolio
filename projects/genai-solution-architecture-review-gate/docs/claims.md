# Claims checked for README.md

- "Rules decide the verdict." | src/genai_solution_architecture_review_gate/core.py:32 | browser: each shortcut case and an edited fact changed the verdict with no model
- "A missing fact gives needs-info." | src/genai_solution_architecture_review_gate/core.py:36 | browser: Unknown fact: abstain answered NEEDS-INFO; pytest checks an empty set of facts
- "The limit: values are loosely checked." | src/genai_solution_architecture_review_gate/core.py:12 | check() passed "no drift", an empty fallback and 1 for true; 5 for monitoring raised TypeError
- "The model's rule ids are checked." | src/genai_solution_architecture_review_gate/core.py:72 | verify(): [R99] [R2] rejected; [r99] [R2] and "R99 [R2]" accepted
- "Sample designs guard the rules." | src/genai_solution_architecture_review_gate/evaluate.py:38 | read of the check branch; browser eval: overall 1 against baseline 1
- "Press **Run the labelled-case eval** to compare all 15 sample designs with their expected verdicts." | src/genai_solution_architecture_review_gate/spec.json:1 | browser eval listed 15 cases
- "A list of 15 sample designs and four shortcut buttons" | src/genai_solution_architecture_review_gate/spec.json:1 | counted the cases listed by the eval

## Not run

- The model path with a real gateway: none here, so the tickbox was disabled. It is covered by tests with a stubbed reply.
- Step "run it": `./run.sh eval` was run and exited 0; `./run.sh serve` was run for a few seconds and answered /health.

## Pictures

pending

## Unsure

none
