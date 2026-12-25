# Claims

- "A path needs each link to be listed in the inventory." | src/cnappdesk/paths.py:38 | browser: four paths on the sample; a made-up inventory with web port listed before SSH and no vulnerable package gave no path
- "A directly public patient store is also a path." | src/cnappdesk/paths.py:59 | internet>bucket-analysis-share shown in the browser
- "Fix order is measured by recomputing." | src/cnappdesk/paths.py:68 | tests/test_scan.py test_least_privilege_fix_breaks_most_paths passed; browser order showed 3, 3, 1, 0
- "The findings come from fixed rules, with no model." | src/cnappdesk/rules.py:116 | read imports of all four modules: no model or network client; Reset gave score 47 again
- "Each finding carries a suggested change." | src/cnappdesk/rules.py:18 | fix_terraform is a required field of Finding; opened one in the browser
- "The checks cover public buckets and databases, buckets and databases without encryption, admin ports 22 and 3389 open to the internet, instance metadata without tokens, roles that allow all actions on all resources, logging that skips regions, and a root user without MFA." | src/cnappdesk/rules.py:28 | read check_resource and check_account
- "100 minus a weight for each finding, not below zero" | src/cnappdesk/rules.py:116 | browser showed 47, then 53
- "Chains found from the internet to stores marked as patient data" | src/cnappdesk/paths.py:38 | the two loops of find_paths; browser walk
- "All findings" | src/cnappdesk/static/index.html:20 | the section of the page that lists each finding
- "Three paths run through a jump host with an open admin port and an administrator role." | src/cnappdesk/inventory.py:19 | browser walk
- "A fourth reaches a public bucket directly." | src/cnappdesk/inventory.py:36 | browser walk
- "The score rises from 47 to 53 and one path is left." | src/cnappdesk/rules.py:116 | browser walk on the live address

## Not run

- Run it was run in a copy of the folder with Python 3.13 (8 tests passed, /health answered), not 3.11.

## Pictures

Pending.

## Unsure

Nothing.
