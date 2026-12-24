# Claims

- "Both runs use the same tasks and random draws." | src/agentattrib/harness.py:104 | tests/test_experiment.py same configuration shows no change
- "The verdict is a paired test." | src/agentattrib/experiment.py:34 | tests/test_experiment.py mcnemar
- "Causes are found by undoing changes." | src/agentattrib/experiment.py:77 | live Find the cause on two complaints
- "The grader reads the answer file." | src/agentattrib/harness.py:167 | read run_trial
- "Three sample complaints, each with the release under test" | src/agentattrib/feedback.py:3 | live page
- "Seven settings you can change against the baseline, and trials per task" | src/agentattrib/harness.py:23 | counted FACTORS
- "Twelve tasks with a trace per task" | src/agentattrib/tasks.py:41 | counted TASKS
- "The result reads **Regression** and the pass rate falls from 98% to 33%." | src/agentattrib/experiment.py:34 | live Run experiment on the first complaint
- "The pass rate rises to 88% but still reads **Regression**." | src/agentattrib/experiment.py:34 | live Try fix on the Engineering complaint

## Not run
- Docker image build not run.

## Pictures
- pending

## Unsure
- none
