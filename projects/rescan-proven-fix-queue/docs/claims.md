# Claims and how each was checked

- "It reads Ticket done, not proven and 2 d left." | src/fixqueue/data.py:39 | worked by hand: oldest of the three alerts is 5 days old, critical allows 7, so 2 are left; read from /api/queue in the container
- "Due dates count from the first alert: critical 7 days, high 30, medium 90, low 180." | src/fixqueue/rules.py:5 | pytest test_the_page_can_show_the_rule_behind_every_due_date checks each finding's due date against these
- "A risk acceptance needs an approver other than the owning team, a written control and an end date at most 90 days out." | src/fixqueue/rules.py:6 | pytest test_an_acceptance_needs_another_approver_a_control_and_an_end; posted 0 and 91 days, both refused
- "Internet-facing with sensitive data goes up one level, and an empty sandbox goes down one." | src/fixqueue/rules.py:52 | pytest test_three_tools_reporting_one_problem_make_one_finding_dated_from_the_first and test_context_lowers_an_empty_sandbox_resource
- "A finding closes through a passing rescan." | src/fixqueue/rules.py:103 | searched the code for the closed status: rescan sets it, followup calls rescan, seed data has none closed
- "The row for this finding shows closed_by_rescan yes, within_sla yes, reopened 1 and its history." | src/fixqueue/api.py:119 | ran the Try it steps against the container and read the CSV row
- "The account number is not sent." | src/fixqueue/ai.py:62 | pytest test_the_model_never_sees_the_account_id_and_a_good_draft_is_used
