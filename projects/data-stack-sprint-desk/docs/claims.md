# What the README says, and what was run to check it

- "Unused means unused by everyone downstream." | src/stackdesk/lineage.py:115 | `test_only_what_nobody_needs_downstream_may_be_stopped`, and dbt's refusal of the naive cut in `test_dbt_refuses_the_naive_cut_that_the_rule_prevents`
- "The job that failed 44 times is stopped: nobody reads it." | src/stackdesk/sample_data.py:67 | counted the FAIL rows of the sample: hours 1, 5, ... 173 make 44
- "The one that failed 3 times is repaired: it made the Revenue dashboard late." | src/stackdesk/sample_data.py:34 | by hand: good builds on nights 1 and 3 are 48 h apart (24 h over), and the last good one is 51.5 h old (27.5 h over), 51.5 h together, as shown
- "It compares each combination of the 12 largest savings, because two jobs can save nothing alone and a lot together." | src/stackdesk/plan.py:16 | `test_savings_are_chosen_as_a_set_because_each_alone_changes_nothing`
- "Work goes to someone who knows the system, or to that person and a learner: half the hours for one, all of them for the other." | src/stackdesk/plan.py:154 | `test_work_only_one_overloaded_person_knows_is_paired_with_who_is_learning_it`
- "A load is slowed only as far as the promise and the build after it leave room." | src/stackdesk/plan.py:244 | `test_a_slower_load_leaves_room_for_the_build_that_follows_it`; failed before the build gap was counted
- "The five tables behind that dashboard join the sprint and other work moves out." | src/stackdesk/static/app.js:95 | pressed Not needed in Chromium: Stop fct_delivery_flow and 4 more came in, two loads went out
- "8 MB of files." | src/stackdesk/main.py:18 | three files of 7.5 MB at once in a 256 MB container: all answered 200, 169 MB used afterwards

## Two figures of the sample worked out by hand

- LOAD_WH, $2,189 a month: it is on all day. X-Small bills 1 credit an hour at $3, so 24 x 3 x 30.4 = 2,188.80.
- HubSpot rows, $2,158 to $245 a month: 6.29 million rows cost 500 + 4 x 350 + 1.29 x 200 = 2,158. Without
  `email_event` 0.49 million stay, and 0.49 x 500 = 245.
