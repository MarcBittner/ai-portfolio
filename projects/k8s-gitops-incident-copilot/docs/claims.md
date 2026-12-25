# Claims

- "All incidents and data are invented." | src/kubeops/scenarios.py:1 | read scenarios.py
- "**Code decides the cause.** Text patterns pick it" | src/kubeops/analyze.py:79 | ./run.sh eval: PASS; live demo blamed [e3]
- "**A model summary is checked.** It must cite evidence tags" | src/kubeops/llm.py:22 | tests with a stand-in model; live model answer passed the citation check
- "nothing tests that the cited line supports the sentence" | src/kubeops/llm.py:22 | read verify()
- "**Commands pass a gate.**" | src/kubeops/actions.py:6 | ran check() on a secret read and a rollout restart: allowed
- "**Evidence is redacted first.**" | src/kubeops/redact.py:4 | test_prepare_never_leaks_raw_secret; live demo showed masks
- "The audit trail is one list shared by all visitors, kept in memory, up to 200 rows." | src/kubeops/actions.py:29 | read AUDIT; rows come back for any caller
- "Nothing reads a live cluster, Prometheus or Terraform state." | src/kubeops/scenarios.py:142 | read the source
- "Twelve incidents, two each of six types" | src/kubeops/scenarios.py:142 | test_eval_gate_passes_and_catches_regression
- "Scores the offline analysis on 12 labelled incidents" | src/kubeops/evaluate.py:12 | ./run.sh eval
- "in the 60 minutes before the alert" | src/kubeops/analyze.py:33 | test_change_outside_window_is_not_implicated
- "Names a cause or says it cannot, correlates changes, proposes steps and drafts a review" | src/kubeops/analyze.py:63 | live demo, four guided incidents

## Not run

- Nothing of the Run it block was skipped.

## Pictures

Pending: a script adds docs/main.webp and docs/after.webp.

## Unsure

None.
