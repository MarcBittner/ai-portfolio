# Claims

- "Code decides the verdict." | src/pr_security_exception_gate/core.py:49 | test_unknown_pr_and_llm_on_pass; live page model run
- "The model's citations are checked." | src/pr_security_exception_gate/core.py:151 | live page: verified answer; read verify()
- "A live secret cannot be excepted." | src/pr_security_exception_gate/core.py:27 | live page: exception on PR-37 rejected
- "An exception needs an owner, a reason, a ticket and an end." | src/pr_security_exception_gate/core.py:27 | read validate_exception
- "A fixed end date expires, a day count moves." | src/pr_security_exception_gate/core.py:16 | read resolve_expiry; live page shows until date moving with today
- "You see the results for 13 prepared cases, by verdict." | src/pr_security_exception_gate/evaluate.py:14 | live page eval

## Not run
- None.

## Pictures
- Pending: a later script takes docs/main.webp and docs/after.webp from the live address.

## Unsure
- None.
