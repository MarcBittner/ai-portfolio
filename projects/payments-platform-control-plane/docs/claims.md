# Claims

- "**A change needs approval before it is applied.** An apply without one is refused." | src/payments_platform/api.py:133 | tests/test_api.py passes
- "**A failed blast-radius check blocks approval.** Some checks compute from the platform, such as version skew and add-on versions." | src/payments_platform/advise.py:38 | local app: Approve on the blocked upgrade refused and logged
- "**A model's wording gets a number check.** A reply with a figure such as 99999 that appears nowhere in the facts or quoted log lines is dropped." | src/payments_platform/explain.py:40 | read
- "**Causes come from log patterns.** Six patterns decide the cause, and a Terraform plan's usual replacement line for a volume or topic can too." | src/payments_platform/diagnose.py:9 | local app: sample incident named; eval passes

## Not run

- The `git clone` line: a copy of the checked-out folder was used.
- `python3 -m venv` (inside `bash run.sh setup`): ensurepip is missing on this machine, so the environment was made with `uv venv`.
- No live demo answers for this project, so the Try it steps were run on a local server.

## Pictures

pending

## Unsure

none
