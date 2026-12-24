# Claims in the README and their evidence

Each line: the sentence, where the code or test is, and what was run. Measured numbers come from one machine with 4 cores, in a container limited to 512 MB and 2 CPUs.

- "In about 20 seconds the Claims row fills from real requests." | src/sharedfate/lab/control.py:34 | Pressed Break claims in a browser at 1360 and 390 px; the row was complete when the status line said the lab is free, about 22 s later
- "Each part answers fewer than half of them in time." | tests/test_lab_faults.py:59 | The lab test checks all five other parts below 50%; three browser runs in the container showed 0 to 5%
- "Now only Claims is red." | tests/test_lab_faults.py:63 | The lab test checks the other five at 95% or more; browser runs in the container showed 100%
- "Booking stops although the service is cut." | tests/test_lab_faults.py:84 | The lab test checks Booking below 50% after the cut; browser runs showed 13 to 15%
- "The example has two faulty lines." | tests/test_check.py:56 | The test, and Read this code in the browser: lines 16 and 27 of the example
- "Before and after the cut there are 4 processes and 20 database connections behind the same router." | tests/test_lab_faults.py:42 | The lab test counts processes in /proc and connections in pg_stat_activity in both layouts
- "While paths move, there is one more process." | tests/test_lab_cut.py:21 | Ten cuts under load; the highest count was 5 each time
- "A box gets its colour from requests alone, and is marked where the scan was wrong by 25 points or more." | web/src/view.ts:17 | npm test; the colour function takes only the measured share
- "**A build check accepts old findings.**" | tests/test_check.py:23 | The test writes a baseline, moves the finding to another line (passes) and adds a route that reaches it (fails)
- "It then makes that cut on a small running service and measures the difference." | src/sharedfate/lab/control.py:489 | Break claims, cut, break claims again in the browser
- "about 66 requests a second" | src/sharedfate/sample/traffic.csv:1 | Added the column by hand: 3990 a minute, 66.5 a second
- "5 small outside servers with a slow switch" | src/sharedfate/lab/outside.py:14 | Counted: insurer, bank, language model, text sender, places
- "scores each grouping of up to nine areas, and uses a greedy search above that." | src/sharedfate/plan.py:16 | test_the_search_finds_the_true_best against a separate brute force, and test_above_nine_areas_the_search_says_it_is_greedy
- "After 5 minutes without a visitor the lab goes back to one service." | src/sharedfate/lab/control.py:40 | Cut the lab in a container, left it unwatched, and /metrics showed 1 slice when read about 7 minutes later; tests/test_alone.py for the rule
- "It lists 7 findings and exits with 1, because no baseline accepts them yet." | src/sharedfate/cli.py:61 | Installed in an empty Python 3.11 environment and ran the command
- "routing rules for AWS that were written but not applied" | src/sharedfate/terraform.py:11 | The file for the sample passed terraform validate (Terraform 1.9.8, AWS provider 5.80.0). Nothing was applied
- "They are not stored, imported or run." | tests/test_upload.py:98 | The test sends code that would write a file and checks that no file appears; the reader process also has a file size limit of 0
- "26 scanner cases, the plan against a brute-force search, hostile uploads, each fault before and after the cut on the running lab, ten cuts under load with no failed request, a killed process, and memory below 480 MB." | tests/test_scan.py:255 | Ran the whole suite with scripts/ci/run-project.sh

## Two numbers of the page, worked out by hand

- **60 + 90 + 150 + 60 = 360.** Plan 1 of the sample on the page: 360 requests lost. The text sender is shared by Sign-in and Booking (60 reminders and 90 codes a minute), and the migration also stops 150 therapist openings and 60 recent notes. Added by hand from traffic.csv.
- **3570 + 1500 + 2700 + 60 + 300 = 8130.** One service in the same count, from the code alone, in the order Claims, Notes, Payouts, Sign-in, Booking. The program prints 8,129, because it rounds each share to three places. After Break claims the page shows a little less (8,092, 8,065 and 8,045 were seen), because the measured row replaces the predicted one and a few requests got through.
