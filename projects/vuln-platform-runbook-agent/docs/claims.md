# Claims checked for the README

- "Rules find the cause." | src/vulnops/analyze.py:65 | eval 2/2 for each cause type; live quiet incident undetermined
- "A change is blamed by three tests." | src/vulnops/analyze.py:83 | live correlation table on oom-1 and network-1
- "The command gate is a short list." | src/vulnops/actions.py:7 | check(): delete refused; terraform apply -destroy allowed
- "Some secret shapes are removed." | src/vulnops/redact.py:4 | redact(): token=abc and an email masked; "password: hunter2" not masked
- "page when burn is at least 14.4 over 1 hour and 5 minutes, or 6 over 6 hours and 30 minutes." | src/vulnops/analyze.py:34 | code read and live alert card
- "the page counts the secret and personal values it removed" | src/vulnops/redact.py:12 | live first incident: jwt, secret_kv, email
- "the check reads citations written like [e4]" | src/vulnops/llm.py:28 | code read; pytest
- "a `terraform apply` runbook step also asks for a second approver name" | src/vulnops/actions.py:46 | dry_run with approver2 "on-call" returned dry_run_ok

## Not run
- Dockerfile build: not run (no image builds in this batch).
- Model narration: not walked in this run.

## Pictures
- Pending: added later by script.
