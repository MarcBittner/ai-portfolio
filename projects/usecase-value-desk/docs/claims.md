# Claims

- "They are ranked by money at stake times data readiness." | src/usecase_desk/engine.py RANK_SQL | test_ranking_puts_unready_data_down_despite_money
- "Tick the after-the-fact column: the value jumps and the brief can no longer be signed." | engine.py check_brief | test_after_the_fact_column_inflates_value_and_blocks_signing
- "All six fields filled, a time window, one role, a number" | engine.py check_brief | test_brief_is_refused_without_number_owner_or_window
- "Nothing typed is kept." | api.py | read: no store, no log of bodies
