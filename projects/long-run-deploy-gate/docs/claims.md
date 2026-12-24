# What the README claims, and what was run

- "It says Do not ship this merge: five simulations would lose 25 h 21 min of solving, two machines would wait, and two export-controlled parts could start on cloud nodes." | tests/test_forecast.py:37 | pytest; added by hand 1:30:00 + 16:26:40 + 3:13:20 + 0:35:00 + 3:36:40 = 25:21:40; read on the page
- "All five runs now save in time." | tests/test_forecast.py:85 | pytest; pressed the button in Chromium at 390 and 1360 px
- "Under Ways to ship this merge are the four steps to do it, with the text to copy." | src/longrun/static/app.js:277 | counted on the page after the guided path
- "The advice becomes Wait for a quiet moment, from Thursday 21:00, with the queue paused." | tests/test_forecast.py:113 | did the step in Chromium; by hand: run 2 dies 21:12:20, 2 min 20 s after its 21:10 checkpoint, run 4 dies 21:25:10, 25 min 10 s after its 21:00 checkpoint, 27 min 30 s in all, under the 1 h limit
- "scripts/record_nomad.py runs a real Nomad 2.1.1 server, asks it to plan 46 edits to a running job, and times how long stopped processes live." | scripts/record_nomad.py:115 | ran the script again with the published 2.1.1 binary: the same 46 plans, stop times within 0.1 s
- "A longer kill_timeout in the same merge does not help the runs it kills." | tests/test_against_nomad.py:19 | recording: started with 1 s, merge says 3 s, lived 1.0 s
- "Even an earlier in-place change does not reach it until the Nomad client restarts." | tests/test_against_nomad.py:29 | recording: 1.0 s before the restart, 3.0 s after it
- "Nomad cuts the grace to the node's max_kill_timeout, 30 seconds if nobody set it." | src/longrun/cluster.py:71 | recording: 10 s asked, 4 s limit, lived 3.9 s; without the setting the agent reports MaxKillTimeout 30s
- "If one is not cleared for a controlled part, no way of shipping passes." | tests/test_forecast.py:80 | pytest
- "A changed field that was not recorded counts as one that kills the run, and the page says so." | src/longrun/jobspec.py:277 | sent a jobspec with other fields to the running container and read the note
- "Every recorded case next to the answer of this app" | tests/test_app.py:58 | pytest; opened the list on the page
- "Batch jobs stop all at once." | tests/test_forecast.py:162 | pytest
- "If a new worker is not healthy before healthy_deadline, Nomad gives up on the rollout." | tests/test_against_nomad.py:53 | recording: four workers, the first was stopped, the deployment failed, three kept running
