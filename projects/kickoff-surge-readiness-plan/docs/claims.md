# What backs the README

- "It costs more, and `gate-scan` still fails for 20 minutes: `ticket-checkout` holds the database connections that the gates need." | tests/test_files.py:37 | pytest, and /api/check on the running container: 19.5 minutes, cause db, $418 against $382. By hand: 60 pods x 20 connections leave 240 of 1,440, enough for 16 gate pods or 6,720 scans a minute; demand is above that for 11.6 + 7.9 minutes
- "Six changes appear, each with who makes it, when it must start and what happens if you skip it." | src/surge/words.py:127 | browser walk at 1360 and 390 px, Monday and Thursday: six rows each
- "The edited files are read from scratch: ready, with 6 failing minutes that the error budget covers." | tests/test_api.py:23 | browser walk: live-scores 0.75 and stream-packager 4.75 minutes, 5.5 together, shown as 6
- "In steps of 15 seconds it moves the autoscaler, the scheduler, new nodes, the vCPU quota and database connections." | src/surge/model.py:7 | tests/test_simulate.py, one hand-worked case for each limit
- "CPU cannot read above its limit, so the autoscaler does not see the people it turns away." | src/surge/simulate.py:93 | pytest test_the_autoscaler_cannot_see_the_people_it_turns_away
- "If it cannot land before the freeze, the planner may not use it." | src/surge/plan.py:157 | 60 plans over 5 days, 4 turnouts and 3 sets of ruled-out changes: no change started after its deadline
- "**Every change has to earn its place.** The planner removes each change in turn and plays the evening again." | src/surge/plan.py:303 | the same 60 plans: taking any single change out made the result worse each time
- "Every change has to earn its place." | tests/test_plan.py:124 | pytest, and the same 60 plans
- "Pods, pools, nodes, quota and connections must equal the plan, or no file is handed out." | src/surge/render.py:126 | pytest tests/test_files.py, and the same 60 plans written and read back
- "Four files, at most 60 kB each." | src/surge/read.py:32 | 3 MB upload and 700 kB of typed text in the browser: both refused with a message
