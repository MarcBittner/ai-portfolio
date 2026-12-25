# Claims

- "A release must pass its checks before it can deploy. An unchecked or blocked release gets a refusal. Limit: the scan findings and canary numbers are sample data, not a real scanner or cluster." | src/drayrel/core.py:159 | deploy of the unchecked R-481 was refused; tests post deploy on unchecked R-483 and blocked R-482 and get 409
- "A spent error budget freezes features, not reliability fixes. So the freeze cannot block its own cure. Limit: "reliability fix" is a label on the release, and nothing checks what the change does." | src/drayrel/core.py:81 | live page: R-484 blocked on the budget, R-485 passed and shipped
- "The canary is judged by fixed limits. Error rate may be at most twice the stable rate or 0.5%, whichever is higher, and p95 latency at most 1.25 times stable. Limit: there is no minimum number of requests, and the measurements are preset." | src/drayrel/core.py:86 | live page: R-483 failed against 0.50% and 225 ms, R-485 passed against 4.40% and 2875 ms
- "The policy and secrets checks read rendered manifests. They read the committed Helm output rather than the values files. Limit: the secrets check looks only at main container variables with names containing PASSWORD, SECRET, TOKEN, KEY or CREDENTIAL, so a password called DB_PWD would pass." | src/drayrel/core.py:67 | renamed the R-482 password variable to DB_PWD and ran secrets_gate: passed
- "Actions are recorded with a SOC 2 criterion. Release checks, rollouts, closed incidents and drills are recorded. Limit: refused actions are not recorded, and a reset or restart clears the list." | src/drayrel/core.py:129 | evidence table filled on the live page; a refused deploy added no row in a local run
- "the image scan blocks a finding marked `critical` or `high` that has a fix, so one without a fix passes." | src/drayrel/core.py:40 | scan_gate on a critical finding with no fix returned passed
- "The image scan blocks it." | src/drayrel/core.py:40 | live page: R-481 blocked by the image scan

## Not run
- This session could not reach a live address. A second reader went through the Try it actions over the API on a local copy, without clicking the page.
- `docker build` and `deploy/render.sh`: not printed; Helm is not installed, so the render test was skipped (13 passed, 1 skipped).

## Pictures
pending: docs/main.webp and docs/after.webp are added by a script later.

## Unsure
none
