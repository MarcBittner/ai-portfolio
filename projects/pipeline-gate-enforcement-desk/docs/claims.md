# What the README says, where it is in the code, and what was run

- "Each pipeline and gate: *Stops it*, *Lets it through*, *Skippable*, *Cannot be told* or *Not there*" | src/gatedesk/static/app.js:2 | The page was opened and the legend read. A workflow that calls another file showed *Cannot be told*, one without a scan *Not there*.
- "The headline counts 17." | src/gatedesk/static/app.js:78 | The five steps of Try it were clicked in order in a browser, at 1360 and 390 px: 13, 16 after step 3, 17 after step 5.
- "All 32 gates are there on paper, and only 13 would stop a bad release." | tests/test_api.py:24 | Counted by hand from the eight sample files: 3 + 1 + 1 + 1 + 1 + 2 + 2 + 2 = 13. The test asks the server for the same.
- "The tests run 47 scripts in three shell modes and compare the exit codes." | tests/test_shell.py:18 | `len(CASES)` printed 47. `pytest tests/test_shell.py` runs each with bash, bash -e and bash -eo pipefail.
- "**The worst way in decides.** A hotfix branch, a manual run or a *skip the scan* switch is a run of its own. Two switches set together are not tried." | src/gatedesk/verdict.py:18 | A workflow whose tests are skipped only when two switches are on was drilled. It showed *Stops it*, which is the limit named here.
- "A script such as `./release.sh` is not opened, so a deployment hidden in it goes unnoticed." | src/gatedesk/catalog.py:285 | A workflow with that script in a job of its own was drilled. The tests gate still showed *Stops it*.
- "It is offered only if the gate then holds on each way in it tried, the gates that held still hold, and no way in is lost." | src/gatedesk/fixes.py:73 | `pytest tests/test_fixes.py`, and step 3 of Try it.
- "Your work stays in the browser tab, also after a reload." | src/gatedesk/static/app.js:61 | A changed estate with two added pipelines was reloaded in a browser and came back the same.
