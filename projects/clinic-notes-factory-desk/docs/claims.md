# Claims

- "It stops at a person after ten tool calls" | src/factory/loop.py STEPS | tests/test_core.py test_two_visitors_do_not_see_each_other
- "the older tests pass, and two rules stop it" | src/factory/rules.py | test_the_quiet_alarm_passes_the_teams_own_tests, test_each_proposal_is_stopped_by_exactly_its_rules
- "the public access rule stops it" | src/factory/rules.py private | test_each_proposal_is_stopped_by_exactly_its_rules
- "The error share rises and traffic goes back." | src/factory/canary.py | test_the_canary_keeps_a_good_change_and_returns_a_bad_one
- "A step limit and a spending limit, checked before each call." | src/factory/loop.py start | test_step_and_spending_limits_stop_the_loop
- "Seven written rules; six are mapped" | src/factory/rules.py RULES | criterion text read 2026-12-31 at Cornell LII and the public copy of the criteria
- "No language model runs" | src/factory/loop.py | no network client in src/
