# What backs the README

For the reviewer. Each line: the sentence, where the code does it, what was run on a local copy and what came out.

- "A command waits for the device." | projects/offline-first-device-sync-lab/src/devsync/sim.py:66 | Cut apac, queued a command, moved 5 steps: 26 waiting there, 0 online. Restored and moved 20: 0 waiting.
- "A repeated command is not run twice." | projects/offline-first-device-sync-lab/src/devsync/sim.py:101 | Six starting numbers, three commands each, one region cut and restored, 120 steps. Box on: applied twice 0 in all six. Box off: 22, 12, 14, 21, 24 and 24.
- "An old command is not run late." | projects/offline-first-device-sync-lab/src/devsync/sim.py:93 | Cut apac for 20 steps with a limit of 12, then restored: 23 devices list it as expired. Break attempt by reading: the time limit is checked before the "already ran" check at line 101, so a command that ran can be listed as expired; see the next line.
- "The command is then listed as expired although it did run." | projects/offline-first-device-sync-lab/src/devsync/sim.py:93 | Ran the simulation with 40 starting numbers and a limit of 3: 148 commands were listed as expired on a device that had run them.
- "Failures are grouped by cause." | projects/offline-first-device-sync-lab/src/devsync/sim.py:128 | The table showed four causes over the runs above. test_failure_groups_by_cause passes.
- "The same steps give the same run." | projects/offline-first-device-sync-lab/src/devsync/sim.py:38 | Two runs with the same steps gave the same state. test_deterministic passes.
- "98 devices confirm the command, and the table under **5 · Failures grouped by root cause** shows why some others did not. Devices that have not been online yet are still waiting and have no row there." | projects/offline-first-device-sync-lab/src/devsync/sim.py:119 | Did the step in a browser after Reset: Acknowledged 98.
- "Press **Queue command** and **Tick +20**: "Applied twice" shows 8." | projects/offline-first-device-sync-lab/src/devsync/sim.py:106 | Did steps 4 and 5 in a browser: 8 and 0 with the box off, 0 and 8 with it on.
- "A flaky link loses the confirmation in 35% of sends." | projects/offline-first-device-sync-lab/src/devsync/sim.py:6 | The value is 0.35 in the code.
- "Sends one of three commands to all devices or one region, with a time limit" | projects/offline-first-device-sync-lab/src/devsync/sim.py:61 | Queued with target all (120 devices) and with one region through /api/command (24 devices).

## Not run

- The live address: this session's network refuses the host. All five steps were done on a local copy in a real browser.

## Pictures

- docs/main.webp and docs/after.webp: pending, taken later by the script.

## Unsure

- Nothing left in the README.
