# Claims

- "One list of standards serves both jobs." | src/platreview/standards.py:180 | read review.py: both call run_checks
- "The scorecard and the change check run the same rules." | src/platreview/review.py:10 | pytest 15 passed; live page
- "Limit: a change check reads one file, so rules about restore tests, on-call and targets are not applied to it." | src/platreview/review.py:79 | pipeline check reports 4 standards
- "Required critical and high gaps block a change." | src/platreview/review.py:81 | live page step 3
- "The rest are warnings." | src/platreview/review.py:82 | live page step 3
- "Limit: a standard set to off is skipped." | src/platreview/review.py:15 | test_advisory_warns_without_blocking_and_off_is_not_checked
- "The plan takes the worst severity first." | src/platreview/review.py:36 | live plan lists critical first
- "Within a severity, smaller jobs go first." | src/platreview/review.py:36 | read the sort key
- "Limit: it does not go back to fill an earlier month with a smaller job." | src/platreview/review.py:41 | read the loop: phase only increases
- "Secret checks go by name." | src/platreview/standards.py:13 | read the pattern
- "They read the settings of three app resource types and top level pipeline variables with names such as password or token." | src/platreview/standards.py:13 | read plain_secrets and literal_pipeline_secret
- "Limit: a plain storage key setting, a job variable or a value in a script line passes." | src/platreview/estate.py:74 | called gate() with each: not blocked
- "It is blocked, with 2 blocking gaps and 1 warning." | src/platreview/review.py:81 | live page step 3
- "Open gaps fall from 31 to 29 and critical gaps from 4 to 2." | src/platreview/review.py:70 | live page step 5
- "**Standards:** 18, across identity, secrets, network, delivery, observability, recovery and cost." | src/platreview/standards.py:180 | counted the list
- "**Dates:** restore test age is judged against a fixed day, 1 June 2026." | src/platreview/standards.py:7 | read the constant

## Not run

- The Run it block was not run as written; tests ran in a shared scratch virtual environment.

## Pictures

pending

## Unsure

none
