# Engineering standards and review checklist

How a pod builds and reviews AI features on this system. Each rule has a test or a CI gate that enforces it.

## Design review checklist (every new tool or metric)

1. Is the metric defined once in `semantic.py`, with a plain-language meaning and a unit? A new number needs a definition before it needs a chart.
2. Can the model reach it only by name? The model gets names and values; code builds SQL with bound parameters.
3. What does the agent do when it is wrong or out of scope? There must be a refusal path and an evaluation case for it.
4. Is every figure in an answer traceable to returned rows? Add the answer shape to the grounding check.
5. Is there a labelled case with an independently computed expected value? No case, no merge.
6. Does the page say which planner answered, and why a fallback was used?

## Decision log

- **Plans, not SQL.** Letting a model write SQL is faster to demo and impossible to certify. Plans are small JSON objects validated against the layer.
- **Rules first, model second.** The rule planner is the floor: the product works with no model, and the model planner is judged against the same cases.
- **Margin is a ratio of sums.** Averaging row-level margins gives a number nobody can reconcile with finance.
- **Evaluation is the release gate.** Prompt, model and metric changes all pass through the same labelled cases.

## Working with engineers

- Pair on the first metric or tool each engineer adds; review the next one asynchronously against the checklist above.
- Review comments cite a checklist item or a decision-log entry, so standards are learned from the code, not from the reviewer.
