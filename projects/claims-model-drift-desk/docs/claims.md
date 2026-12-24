# Claims: claims-model-drift-desk

Run on a local copy with the printed commands (7 tests passed) and a Chromium walk of the page.

- "Retraining on a broken feed is refused." | src/claimdrift/store.py:111 | "Retrain anyway" on September: "Refused", and the attempt is in the log. Emptying `prior_auth` on one claim in twelve in July left the finding "Healthy", so the README names that limit
- "The finding comes from fixed rules." | src/claimdrift/store.py:77 | The five months gave healthy, watch, feed, retrain and rollback. September with the bad release as well still read "feed", so the README names that limit
- "The person who trained a model is refused as its approver." | src/claimdrift/store.py:139 | "analyst" trained; "analyst" and " ANALYST " were refused; "reviewer" was accepted
- "A challenger has to beat the serving model." | src/claimdrift/store.py:142 | Page: 0.81 against 0.599 on 2,000 held-out claims. With the challenger's score forced down, approval was refused
- "Better is not the same as good: after the October fix, recall is still below the release limit, and the page says so." | src/claimdrift/store.py:96 | Page after approval: recall 0.603 against 0.735, "Still below the release limit after the fix"
- "September is selected and reads **Broken data feed**: `prior_auth` is empty on 79% of claims." | src/claimdrift/store.py:80 | Page: "prior_auth is empty on 79% of claims"
- "Accepted months, repairs, rollbacks, trainings and approvals, with name and time. Of the refusals, only the wrong fix and a trainer approving their own model" | src/claimdrift/store.py:112 | One new entry each: accept, repair, rollback, train, approve, the wrong fix on September, and approval as " A " after "a" trained. No entry: a name of two spaces, an empty name at approval, a closed month, no challenger, a challenger that is not better

## Not run

- The live address: this network refuses it. The Try it steps were done on a local copy.
- The training scripts in a cloud service. The project's test runs both of them locally.

## Pictures

Pending. `docs/main.webp` and `docs/after.webp` are linked and are taken later by a script.

## Unsure

Nothing left. Sentences that could not be shown were deleted.
