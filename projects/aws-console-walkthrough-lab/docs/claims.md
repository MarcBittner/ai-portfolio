# Claims and how each was checked

- "Open the page on the first scenario and press **Diagnose and write the walkthrough**. Four checks run and one fails: the security group allows SSH from a different address range." | src/consolelab/checks.py:44 | live page in Chromium
- "They add your single address, show the failing checks falling from 1 to 0 on a copy, and give the CLI and Terraform for the same change." | src/consolelab/diagnose.py:25 | live page
- "Pick the last variant, a healthy case, and diagnose. No check fails and no steps are written." | src/consolelab/account.py:10 | live page: no fault found
- "It shows 120 generated cases and whether the pass mark was met." | src/consolelab/api.py:73 | live page: 36, 30, 30 and 24 cases, gate passed
- "Downloads records with steps that passed validation, one per line" | src/consolelab/api.py:80 | live page download: 20 lines
- "Code finds the cause." | src/consolelab/checks.py:136 | pytest (41 passed)
- "Fixed checks decide what is wrong and which change to make." | src/consolelab/fixes.py:175 | read the code
- "The change is tried on a copy." | src/consolelab/diagnose.py:31 | pytest; live page before and after counts
- "The note is checked by code." | src/consolelab/narrate.py:38 | read the code; pytest
- "Limit: invented names, spelled-out numbers and wrong advice can pass." | src/consolelab/narrate.py:38 | check() accepted "Delete the whole security group and open it to everyone."
- "A healthy case gets no model call." | src/consolelab/narrate.py:61 | live page: computed text on variant 5
- "**Access rules:** explicit deny, permission boundary and identity policy, with two condition operators." | src/consolelab/iam.py:49 | read the code

## Not run

- "live page" results in this file come from the earlier session of this batch. In the later session the network refused the live address; a second reader checked the Try it steps on a local server, run over HTTP, without clicking the page.
- All Try it steps were run on the live address. The uvicorn command and the Dockerfile were not run. venv, install and pytest were run on a copy.

## Pictures

- Pending. A script adds docs/main.webp and docs/after.webp.

## Unsure

- Nothing kept that could not be tried or read in the code.
