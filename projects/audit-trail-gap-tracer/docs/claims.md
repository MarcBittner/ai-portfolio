# What backs the README

Run `pytest -q` from the project folder. Each line quotes a sentence, names the code, and says what was run.

- "27 of 33 moves succeed." | tests/test_trace.py:184 | test_the_attack_counts_in_the_readme; by hand 5 of 8, 5 of 8, 9 of 9 and 8 of 8
- "No path is losing new records any more, and 15 of 33 moves still succeed." | tests/test_trace.py:184 | same test; Apply sprint 1 pressed in a browser
- "All four paths pass and 0 of 37 moves succeed." | tests/test_trace.py:184 | same test; Apply all pressed in a browser
- "Records that were not written come first." | src/auditpath/fixes.py:213 | test_the_backlog_order_is_lost_then_erasable_then_stoppable_then_unprovable
- "Doubt counts against the defender." | src/auditpath/iam.py:199 | test_unknown_bucket_policy_is_never_a_pass and test_deny_with_a_condition_that_cannot_be_evaluated_is_not_credited
- "One exception, said on screen: a service control policy (SCP) on an organizational unit is assumed to cover the platform account." | src/auditpath/facts.py:438 | test_an_scp_on_an_ou_is_counted_and_the_assumption_is_said
- "Compliance mode binds the account root; governance mode can be bypassed." | src/auditpath/engine.py:91 | test_hardened_plan_is_clean_even_for_the_account_root and test_admin_cannot_stop_the_trail_but_can_still_gut_it
- "An SCP that is unattached, or attached to another account, is not counted." | src/auditpath/facts.py:429 | test_unattached_scp_protects_nothing and test_an_scp_on_another_account_protects_nothing_here
- "A role that an SCP exempts must itself be guarded." | src/auditpath/engine.py:68 | test_taking_over_the_role_an_scp_exempts_is_a_way_round_it
- "A change is judged by the same tracer." | src/auditpath/engine.py:406 | test_every_fix_together_closes_every_gap_and_undo_reopens
- "It counts new records only: lost ones stay lost." | src/auditpath/engine.py:457 | test_applied_changes_do_not_promise_older_records
- "The samples are real plans." | terraform/leaky/main.tf:1 | terraform 1.9.8 with AWS provider 5.100.0, plan and show -json on both folders, 2026-12-24
- "nothing is stored." | src/auditpath/main.py:58 | test_trace_sample_and_apply; two browsers at once and a container restart
- "2 MB and 1000 resources per plan." | src/auditpath/facts.py:16 | test_oversized_plans_are_refused and test_refusals_are_422_or_413_never_500
