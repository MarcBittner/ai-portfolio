# Claims

- "The page and the command line share the gate code." | src/feature_platform/gate.py:18 | aprg-gate on v3 and the live gate button
- "Promotion needs a passing report." | src/feature_platform/engine.py:152 | live: v3 promotion refused; v2 promoted after its gate
- "The gate does not call a model." | src/feature_platform/engine.py:64 | read evaluate_prompt and reference_model
- "Classify calls are metered and budgeted." | src/feature_platform/engine.py:208 | live replay: one tenant throttled
- "Gate checks for a version not in production: accuracy of at least 0.80 on 30 labelled comments, at least 0.75 of the pipeline rows routed right, no theme losing more than 0.15 recall, and an estimated prompt token count at most 2.5 times the baseline's." | src/feature_platform/data.py:6 | counted the cases; thresholds in engine.py
- "Takes 15 records, rejects the bad ones and labels the rest with a theme" | src/feature_platform/data.py:58 | live pipeline and workflow run; the 4 rejected rows are not routed

## Not run
- Docker image build not run. The live model was not used.

## Pictures
- pending

## Unsure
- none
