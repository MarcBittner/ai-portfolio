# Claims

- "Publishing, delivery and deletion are decided by ordinary code." | src/release_desk/web.py:38 | live app, release, delivery and retention gave the same results as the tests; the model is called only in triage
- "Retention keeps what customer sites run." | src/release_desk/policy.py:93 | POST /api/retention keep_releases=1 dev_days=0: 18 deleted, no site broken
- "It is not published, and a table lists the six layers that differ." | src/release_desk/oci.py:66 | live app, Run release on scenario 2
- "This section always delivers the clean release, whatever you ran above." | src/release_desk/web.py:93 | live app, delivery after running scenario 3 admitted the clean release
- "The second deletes 9 manifests and keeps 18." | src/release_desk/data.py:58 | live app, Plan the cleanup: Delete 9 manifests, keep 18

## Not run

Nothing left out. The Try it steps ran on the live address; ./run.sh setup, test and eval ran locally on a copy.

## Pictures

Pending.

## Unsure

None.
