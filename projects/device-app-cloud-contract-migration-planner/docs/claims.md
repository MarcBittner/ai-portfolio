# Claims

- "The plan is blocked, with a cloud cause and a local pairing cause." | src/dacm/sim.py:88 | Chromium on the local app: Big-bang cutover showed BLOCKED with both causes
- "`local_pairing_v2_writer_v1_reader` stays, and a few late failures appear as `cloud_contracted_v1`." | src/dacm/sim.py:75 | step 2 in Chromium: 277,850 and 4,540 sessions
- "Local pairing failures shrink, and dropping v1 early now costs more." | src/dacm/sim.py:77 | step 3 in Chromium: local 277,850 to 23,230; contracted 4,540 to 35,580
- "The fields fill with an approved plan." | src/dacm/sim.py:125 | Show the safe plan: writers 9, drop 18, forced weeks 5 and 5, APPROVED
- "Failed sessions per cause, added over 20 weeks" | src/dacm/sim.py:103 | read the loop
- "The same plan gives the same answer." | tests/test_core.py:38 | pytest: best_plan twice equal; no random import in sim.py
- "The adapter does not fix the direct link." | src/dacm/sim.py:77 | read the branch; step 2 kept 277,850 local pairing sessions with the adapter
- "A week blocks the plan when its failure share, rounded to two decimals, is above 1%." | src/dacm/sim.py:119 | ran simulate on several plans; blocked exactly when a week was above 1
- "The limit: with no adapter, an approved plan can still list a blocking line about the missing adapter." | src/dacm/sim.py:115 | simulate(20, 20, False, 2, 2): approved, with the adapter line in blocking
- "It keeps the adapter on, puts both forced upgrades in the same week from 1 to 6, and ships writers one to four weeks later." | src/dacm/sim.py:127 | read the three loops
- "Of those it approves, it takes the earliest v1 drop." | src/dacm/sim.py:133 | read the sort key (drop week first)
- "The limit: the weekly share adds them and stops at 100%, so a session that two causes would hit counts twice." | src/dacm/sim.py:78 | read the sum
- "Adoption: each week 22% of the firmware on older versions moves to the newest release, and 15% for the app." | src/dacm/sim.py:6 | read the rates and _step
- "A forced week moves 88% of firmware 3.0, or 95% of app 7.0." | src/dacm/sim.py:7 | read _step: forced rate applies to the oldest version
- "Sessions: the model assumes 100,000 sessions a week." | src/dacm/sim.py:5 | page shows the same line
- "Inputs: writer and drop weeks run from 1 to 20, forced weeks from 0 to 20, where 0 means none." | src/dacm/api.py:16 | posted write_week 21: 422
- "A drop week before the writer week is moved up to it." | src/dacm/sim.py:31 | posted write 8, drop 2: plan returned drop 8
- "Without an adapter: the drop week does not change the result." | src/dacm/sim.py:74 | read the branches: the drop week is read only when the adapter is on
- "A rough edge: if old installs never fall under 1% within 20 weeks, a blocking line can read "week None"." | src/dacm/sim.py:113 | step 2 in Chromium showed "in week None"
- "The safe plan comes from a narrow search." | src/dacm/sim.py:99 | read the search loops; Show the safe plan filled 9, 18, 5, 5
- "Causes are counted separately." | src/dacm/sim.py:78 | read the sum

## Not run

- The live demo address: this session's network refuses the host. The Try it steps were run on a local copy in Chromium.
- Python 3.11: run here on Python 3.13.
- The Dockerfile was not built.

## Pictures

Pending (added later by a script): docs/main.webp, docs/after.webp.

## Unsure

- Nothing kept that was not tried or read in the code.
