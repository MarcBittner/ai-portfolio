# Claims

Where each checked sentence of the README is decided, and what was run.

- "AI use needs a fix in 7 of 10 groups, and training is the right first step in 1." | src/stallfinder/main.py:126 | test_sample_tells_the_story_the_screen_promises, and read on the page
- "Of 4 booked workshops, 3 are marked Hold." | src/stallfinder/rules.py:206 | the same test, and counted on the page
- "The answer is "Do not book it": 44 of 58 licensed people already passed the check, and no tool is approved for their controlled data." | src/stallfinder/sample.py:24 | pressed Check idea in the container and read the answer
- "Six groups fit in 52 of 60 hours." | src/stallfinder/plan.py:88 | added by hand from the page: 3 + 16 + 3 + 10 + 9 + 11 = 52
- "Press Insist on it and the plan shows the price: 12.9 saved hours a week less than the best plan." | src/stallfinder/plan.py:131 | pressed in the container after Undo: 57.7 without, 44.8 with, 12.9 apart
- "Where under 60% of licensed people passed the check, the app compares weekly use by those who passed the check and those who did not." | src/stallfinder/rules.py:105 | test_training_is_ruled_out_when_trained_people_stop_as_often
- "If the gap is under 10 points, training is ruled out." | src/stallfinder/rules.py:107 | the same test: 25% against 25%
- "This needs five people on each side." | src/stallfinder/rules.py:101 | read; with fewer the app calls skill the break and shows no comparison
- "A group marked as open data is still flagged when at least three people, and a quarter of those who tried the tool, had prompts blocked in the last four weeks." | src/stallfinder/rules.py:79 | test_blocked_prompts_overrule_a_group_marked_open: 3 of 12 is flagged, 2 of 12 is not
- "A task needs five timed runs, and time spent checking is taken off." | src/stallfinder/loader.py:57 | test_a_task_timed_fewer_than_five_times_is_unknown_not_good; the 60.5 hours on Return recounted from the CSV files with a separate script
- "A draft with a figure that is not in the data, no mention of the request, or training where training is not the cause is thrown away." | src/stallfinder/note.py:69 | test_a_wrong_draft_is_thrown_away_and_the_rules_take_over, and a stand-in gateway that added a figure
- "40 groups, 60,000 rows a file and 4 MB together." | src/stallfinder/loader.py:15 | test_too_large_and_unknown_requests; 40 groups with four requests at once in a 256 MB container
