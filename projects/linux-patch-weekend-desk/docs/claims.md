# Claims and where they are backed

Tests are in `tests/`; "sample" is the sample fleet in `src/weekend/sample`, counted by hand.

- "Read the first line: 9 of 12 hosts can be patched." | src/weekend/desk.py:29 | test_waves_send_one_of_each_kind_first_and_split_the_pair; by hand: 12 hosts less gpu-train-02 (job), gpu-infer-01 (no module) and web-01 (nothing open)
- "Three choices show what each one costs." | src/weekend/rules.py:295 | test_running_job_asks_for_a_decision_and_the_advice_follows_the_dates; by hand: 71 hours on 8 cards is 568 GPU-hours
- "It is back in service, its finding is open again, and Exceptions to sign now has three rows." | src/weekend/rules.py:559 | test_rollback_returns_the_host_to_service_but_not_to_done
- "7 hosts are proved patched." | src/weekend/rules.py:362 | test_the_weekend_ends_with_what_was_proved
- "One answer per host, with the findings and evidence behind it" | src/weekend/desk.py:29 | each host of the sample opened in a browser
- "Vendor builds are compared the way rpm compares them." | src/weekend/evr.py:10 | test_versions_sort_as_rpm_sorts_them; the 21 pairs of tests/rpm_vercmp.txt were run again through rpm 4.16.1.3
- "A GPU host gets the newest kernel that clears a CVE and has a module package for its driver, or the headers DKMS needs." | src/weekend/rules.py:111 | test_gpu_host_takes_the_newest_kernel_its_driver_has_a_module_for, test_dkms_needs_the_matching_devel_package
- "If the cause is not known, the whole group waits, also a host planned for after the window." | src/weekend/rules.py:538 | test_failure_of_unknown_cause_stops_the_whole_group, test_unknown_failure_also_stops_like_hosts_planned_for_after_the_window
- "Output collected before the window is ignored." | src/weekend/rules.py:371 | test_evidence_from_before_the_window_proves_nothing
- "the first wave has 90 minutes, later ones 45, with up to four hosts." | src/weekend/rules.py:484 | test_a_short_window_moves_the_last_waves_to_the_next_one
- "Two hosts with the same `ha_pair` go in different waves." | src/weekend/rules.py:362 | 4,000 random fleets, decisions and results: 10,149 waves, no pair in one wave, no later wave above four hosts
- "two visitors cannot disturb each other, and a restart loses nothing, because each request carries the whole question." | src/weekend/main.py:16 | two browser contexts at once; container stopped and started, then the page reloaded
- "400 hosts, 6 MB of text and 30,000 findings per request." | src/weekend/desk.py:11 | test_a_fleet_of_real_size_is_answered_and_a_larger_one_is_refused_in_words, test_too_much_text_is_refused_with_and_without_a_stated_length
- "At 1,500 packages a host, 6 MB is about 90 hosts." | src/weekend/main.py:16 | 64,322 bytes measured for one generated host; six fleets of 90 sent at once to the container with 192 MB
- "Evidence older than 72 hours is refused." | src/weekend/rules.py:9 | test_old_evidence_is_refused_and_missing_evidence_is_named
