# Claims in the README

- "A fix is tested against the old policy too." | src/policy_rollout/rollout.py:296 | tests/test_rollout.py::test_a_fix_the_old_policy_refuses_cannot_go_first and ::test_fix_first_needs_every_fix_a_look_and_the_old_policy
- "The override is as narrow as the blocked jobs." | src/policy_rollout/transition.py:25 | ::test_the_override_widens_only_what_blocks_and_stops_no_job, and 4000 random rule pairs in tests/test_rules.py::test_a_widened_rule_admits_what_either_rule_admits
- "What cannot be judged is not a pass." | src/policy_rollout/rules.py:13 | tests/test_rules.py::test_what_the_platform_fills_in_is_not_guessed, tests/test_rollout.py::test_policy_replaced_or_unreadable_holds, ::test_a_job_list_that_does_not_say_who_runs_the_job_is_not_a_pass and ::test_moved_blocks_do_not_hide_a_group_that_the_same_plan_takes_away
- "The sample repairs were planned again by Terraform." | infra/make_sample.py:152 | ran the script with Terraform 1.9.8, Terragrunt 0.93.0 and the databricks provider 1.90.0: each of the three new plans reads "0 to add, 1 to change, 0 to destroy"; tests/test_rollout.py::test_the_second_plan_is_clean reads them
- "The red box says that 11 of 26 jobs could not start." | tests/test_rollout.py:34 | counted by hand from sample/inventory.json: river gauges 3, soil survey 2, air quality 4, finance 2; ::test_the_plan_is_green_and_eleven_jobs_would_not_start
- "the page takes 2 MB and 300 jobs." | src/policy_rollout/main.py:19 | tests/test_app.py::test_too_large, and six heavy uploads at once against the container with 256 MB: no crash, slowest answer 4.1 s with half a processor

## Where the policy rules come from

The text of the official Databricks SDK for Python (`apply_policy_default_values`, policy compliance for jobs, policy edit and delete) and the published policy definition reference. That a job cluster which breaks its policy is refused at its next start is an assumption: no workspace was used.

Read in the published source: entries of `databricks jobs list` have no `run_as_user_name` (SDK 0.180.0, class BaseJob), and `databricks jobs update` takes the job number inside the JSON when `--json` is given (CLI 1.34.0). No command was sent to a workspace.
