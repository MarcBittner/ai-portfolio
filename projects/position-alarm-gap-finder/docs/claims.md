# Claims in the README, and how each was tried

- "Fault tests can all pass while a fault between them moves the vehicle metres away with no alarm." | cpp/bench.hpp:33 | tests/test_story.py: test_both_drift_tests_pass, test_the_drift_between_them_is_missed
- "Drifts from 0.038 to 0.32 m/s get past the filter, and the worst trip is 8.7 m off." | web/src/main.ts:72 | pressed Look between the tests in the running container
- "The page tries 64 combinations of two settings." | web/src/model.ts:110 | GROWTHS and SCALE_LIMITS have eight values each; pressed Find settings that pass
- "In the sample, each one alone still leaves misses." | cpp/filter.hpp:54 | tests/test_story.py: test_one_change_alone_leaves_part_of_the_gap_and_both_close_it
- "With 0 misses in 50 trips the real rate could still be 5.8%." | cpp/bench.hpp:140 | set Trips for each test to 50 in the running container
- "0 of 300 gives 0.99%, which is just under the 1% that the requirements allow." | cpp/bench.hpp:140 | cpp/tests.cpp and the Could be column
