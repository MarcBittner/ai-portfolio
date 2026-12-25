# Claims

- "The model only words the weekly note." | src/patchdesk/update.py:52 | test_update_rejects_invented_numbers_and_hidden_overdue passed; live app fell back naming the number 100
- "A draft is shown when each run of digits in it is found among the facts." | src/patchdesk/update.py:28 | read of problem()
- "A finding closes on scan evidence." | src/patchdesk/store.py:91 | test_item_closes_only_after_a_scan_stops_reporting_it passed
- "A patch date is checked." | src/patchdesk/rules.py:14 | live app refused a Saturday; release-day test passed
- "The page refuses today, past days, weekends, days next to a release and a day already planned for the pair partner." | src/patchdesk/rules.py:14 | read of window_problem
- "A desktop group waits for passing checks." | src/patchdesk/store.py:123 | live app held Pilot on the failing check
- "Release is refused until the checks have run and passed." | src/patchdesk/store.py:125 | test_image_is_held_until_the_failing_check_is_fixed passed
- "Plans dates for five servers and takes changes you make" | src/patchdesk/data.py:12 | live app planned dates

## Not run
- none of the Try it steps: walked on the live address on 12-24

## Pictures
pending

## Unsure
none
