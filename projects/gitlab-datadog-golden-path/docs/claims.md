# Claims, for the reviewer

Everything was run on a local copy with Python 3.11, because this session's network blocks the live address. "Browser" means Chromium against that local copy.

- "One failed check stops the release." | src/goldenpath/platform.py:68 | Browser: refused for drift, for a pipeline that had not run, and blocked after Simulate a failing release. document-upload is blocked at 12% budget.
- "Each sample service carries the right tags, so that check does not fail here." | src/goldenpath/platform.py:15 | Read: the tags are the same constant for sample and new services, and no action changes them.
- "An alert needs two time windows." | src/goldenpath/platform.py:62 | Raised the 1 hour rate alone on a service: both monitors stayed quiet.
- "Limit: errors that stay under 6 times the allowed rate raise no alert." | src/goldenpath/platform.py:9 | Set all short windows to 5.9 times the allowed rate: no monitor fired and the release stayed ready.
- "A new service gets its pipeline, objective and alerts together." | src/goldenpath/templates.py:144 | Browser: the new service lists five files under File. test_generated_pipeline_gates_production passes.
- "The app's tests read the pipeline as YAML but do not run it, or the Terraform." | tests/test_platform.py:64 | Read the tests. Terraform and a GitLab runner are not available here, so neither was run.
- "The generated pipeline checks the error budget before production." | src/goldenpath/templates.py:106 | The test asserts the needs list and the manual rule. The script gave 0 at 99.99% and 1 at 99.9% for a 99.9% target.
- "Limit: a first release has no objective to read, so the script lets it pass." | src/goldenpath/slo_gate.py:28 | Ran `main` with an empty SLO_ID: prints PASS and returns 0.
- "It also passes if the id of the objective cannot be read." | src/goldenpath/templates.py:87 | Ran that line of the job in a shell where the terraform command fails: it writes an empty SLO_ID, and an empty id returns 0, as above.
- "A rollback calms the alerts, but the budget already spent stays spent." | src/goldenpath/platform.py:122 | notice-delivery: 38% before and after the rollback, both monitors quiet after it.

## Not run

- The Try it steps on the live address: this session's network refuses it. The same steps were done in a browser on the local copy, and the results in the README come from there.
- The generated GitLab pipeline and Terraform modules: no runner, no Terraform and no accounts here.
- `ci/slo_gate.py` against Datadog itself: the tests use a stand-in answer.

## Pictures

- `docs/main.webp`: pending. Screen to take: after Reset sample data, with the four services.
- `docs/after.webp`: pending. Screen to take: eligibility-lookup after the refused Promote to production, with the gate and the drift table.

## Unsure

- None.
