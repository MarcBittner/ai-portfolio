# Claims and where they are held

- "A step is written down as started before it runs, so "started" looks the same whether it happened or not." | lib/move_recovery/operation.rb:41 | rake test, test_the_journal_reads_the_same_on_both_sides_of_a_step
- "The tests compare both in 56 real trials." | test/test_real.rb:42 | rake test, test_every_forecast_matches_what_was_measured
- "The count falls from 6 of 14 to 0." | test/test_rules.rb:197 | live check against the container, test_six_checks_make_the_retry_safe_everywhere_and_the_seventh_adds_nothing
- "The limit: if both servers may hold writes, or the last copy left was never promoted, the app stops and leaves it to a person." | lib/move_recovery/advice.rb:30 | rake test, test_two_servers_with_writes_stop_for_a_person and test_a_last_copy_that_was_never_promoted_is_left_to_a_person
