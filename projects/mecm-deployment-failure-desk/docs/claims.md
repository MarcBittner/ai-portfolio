# Claims checked against the code

- "A PC with two faults shows the second after the first is fixed." | src/mecmdesk/diagnose.py:1 | live page: CIC-IMG-0001 showed the boundary, then the window
- "This stops at the order coded here, which is not the only order an engineer could use." | src/mecmdesk/diagnose.py:56 | code read
- "It counts a PC under its first fault alone." | src/mecmdesk/diagnose.py:1 | live page: window count rose from 8 to 18 after the boundary fix
- "Code replaces a draft for some error codes, names and figures that the evidence lacks." | src/mecmdesk/brief.py:38 | code read of guard; tests/test_api.py
- "Each script declares it." | src/mecmdesk/remediations/add-subnet-boundary.ps1:1 | pytest tests/test_core.py
- "A ring needs 95% installed and 97% of clients active, or the rings after it show held." | src/mecmdesk/rollout.py:8 | pytest; live page, every ring healthy after the fixes
- "**Data:** 313 invented PCs at four locations, built the same way on each start." | src/mecmdesk/sitedata.py:1 | 20+84+156+53 in the live ring table

## Not run
- Run it commands: see the reviewer run. Try it was walked on the live page.

## Pictures
The two pictures already in docs/ were kept.

## Unsure
none
