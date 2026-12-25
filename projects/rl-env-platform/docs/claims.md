# Claims

- "Success on the `lava` slice fell from 1 to 0, and the other slices did not change." | src/rl_env_platform/analysis.py:9 | live page step 1
- "The gate compares success on each slice and the mean return overall, with a limit of 0.05 on either drop." | src/rl_env_platform/analysis.py:33 | rlenv gate printed limit -0.05 on every check
- "Digits in a reply are matched against the comparison, and a mismatch the check finds swaps in the code's summary." | src/rl_env_platform/summarise.py:60 | test_number_check_accepts_registry_numbers_and_rejects_invented
- "It stores the config, seed, evaluation set, a hash of the environment source and a hash of the result." | src/rl_env_platform/registry.py:9 | live registry columns; reproduce matched 833bf30362c7
- "A job with the same domain, config, seed, environment hash and evaluation set points at the existing run, unless forced." | src/rl_env_platform/jobs.py:39 | read run_key and _attempt
- "Each result is scored on 30 fixed seeds per slice." | src/rl_env_platform/trainer.py:11 | EVAL_SEEDS range(1000, 1030)
- "**Retries:** at most three attempts, only for transient faults." | src/rl_env_platform/jobs.py:15 | live step 5 showed 2 attempts
- "**Restarts:** by default the registry is held in memory, so it returns to the four preloaded runs." | src/rl_env_platform/registry.py:21 | live page opened with four runs
- "Needs Python 3.11 or newer. Run from this folder. The app is then on port 8080." | pyproject.toml:11 | ran install, pytest and rlenv gate in a copy

## Not run

- Every Try it step was run on the live page.

## Pictures

- pending

## Unsure

- None.
