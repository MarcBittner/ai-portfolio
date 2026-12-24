# Claims: monitor-gated-releases

Run on a local copy with the printed commands (17 tests passed) and a Chromium walk of the page.

- "Missing data fails a stage." | src/releasegate/engine.py:57 | advisor-availability in test: "the monitors returned no data". `gate.bake` with OK, OK, No Data returned "m2 is No Data"; with a single OK monitor it passed, so the README names that limit
- "A release that passed test can still be rolled back in production." | src/releasegate/engine.py:22 | 4.8.0 passed test, then "Rolled back in minute 4: Failed requests reached 2.47%, limit 2%". With Quiet morning it stayed in production
- "The board and the Terraform file share one list of services and limits." | src/releasegate/emit.py:3 | Changed one limit in the list: the test on the committed file failed. Restored it: the generator output equals the file, 36 monitors
- "A generator writes the 36 monitors, and a test fails when the committed file is out of date." | tests/test_api_and_files.py:25 | `grep -c '^resource' terraform/monitors.tf` gives 36: four services, three stages, three monitors
- "Production asks for more than a passed test." | src/releasegate/engine.py:89 | Empty approver: refused. call-routing at 47 days: refused. The approver "x" was accepted, so the README names that limit

## Not run

- The live address: this network refuses it. The Try it steps were done on a local copy.
- `azure-pipelines.yml` in Azure DevOps and `terraform/monitors.tf` against an account: no accounts here. The project's tests check the shape and content of both.

## Pictures

Pending. `docs/main.webp` and `docs/after.webp` are linked and are taken later by a script.

## Unsure

Nothing left. Sentences that could not be shown were deleted.
