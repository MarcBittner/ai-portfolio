# Claims and their checks

| Claim | Check |
| --- | --- |
| Answers are quoted and cited, and nothing is answered when nothing matches | `test_no_answer_when_nothing_supports_one`, `test_exact_code_is_found_by_keyword_search` |
| Search is scored against known right articles | `test_scores_are_marked_against_known_answers` |
| Difference-in-differences is nearer the planted effect than the naive figure | `test_adjusted_estimate_is_nearer_the_planted_effect_than_the_naive_one` |
| No effect is claimed when the placebo fails | `test_no_claim_when_adopters_were_already_pulling_away` |
| A 20% loss of logs blocks the decision | `test_lost_logs_block_the_ab_decision` |
| CUPED narrows the interval | `test_cuped_narrows_the_interval` |
| The SQL shown is the SQL that runs | `test_shown_sql_is_the_sql_that_runs` |
