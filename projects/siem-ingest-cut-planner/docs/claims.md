# Claims in the README and what backs them

- "Volume falls from 3,635 to 1,845 GB a day, but 8 detections stop." | tests/test_reader_files.py:123 | pytest; by hand 3,635 - 620 - 410 - 180 - 400 - 40.5 - 140 = 1,844.5
- "With 1 failed sign-in in 10 kept, about 1.4 of the 14 test events get through." | src/cutplanner/replay.py:190 | pytest test_a_sampled_count; by hand 14 x 0.1 = 1.4; read on the page
- "Volume is 2,185 GB a day, under the 2,273 that the 2,500 tier allows after 10% growth." | tests/test_api.py:21 | pytest, 2,184.9 and 2,272.7; by hand 2,500 / 1.10 = 2,272.7
- "One detection has to go, **Bulk object download by one role**, and the page asks for a named risk owner." | tests/test_api.py:30 | pytest; button 2,000 pressed after the plan
- "Below 95% the rule counts as lost." | src/cutplanner/replay.py:12 | pytest test_sampling_is_a_probability: 0.5 counts as lost
- "The plan gives up the least detection weight." | tests/test_reader_files.py:97 | pytest: 12 random estates against a search of the 128 mixes of 7 filters
- "It does not drop or sample a source marked `retain`." | src/cutplanner/replay.py:257 | pytest test_retained_source_may_not_be_sampled and the brute force search
- "A rule without a test case blocks a clear verdict when a cut changes the volume of its log source." | src/cutplanner/replay.py:219 | pytest test_a_rule_without_a_test_blocks_the_cuts
- "A replay stops after 8 seconds." | src/cutplanner/main.py:16 | four heavy plans at once against the container: each refused with a message after 8.1 to 8.2 seconds
