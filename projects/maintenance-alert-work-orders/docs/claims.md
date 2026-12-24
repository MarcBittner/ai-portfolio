# Claims

Run on a local copy, Python 3.11, Node 22 and PostgreSQL 16. "Stub" is a small local server that answers `/v1/chat/completions` with a text of our choice.

- "A new version has to pass a test before it goes live." | src/alertdesk/api.py:122 | POST promote for v4 without the button gave 409; pytest, test_release_gate_promotes_the_better_version_and_blocks_the_others
- "Both versions run on the same 90 labelled cases, and the server repeats the check when you promote." | src/alertdesk/db.py:41 | the table head read "90 test cases" after a reset
- "Limit: a measure may drop by up to one point, and a correction from a technician is taken as true without a second look." | src/alertdesk/release.py:43 | read in the code; a rejection of P-104 as Shaft misalignment became case 91
- "A change that sounds better can lose." | src/alertdesk/models.py:115 | Run release check on v3 with v2 live
- "It finds the right past job in 83% of the fault cases, against 98% before, so it is blocked." | src/alertdesk/release.py:34 | release check of v3 over the API after a reset: 0.833 against 0.983
- "Steps and parts are copied, not written by a model." | src/alertdesk/draft.py:46 | drafts for the five alerting machines compared with the steps in data.py
- "Limit: if none is found, the draft falls back to two general steps and proposes no parts." | src/alertdesk/draft.py:46 | draft for C-201 over the API: no cited order, no parts
- "The model may only reword the summary." | src/alertdesk/draft.py:94 | stub: a good reply changed the summary only; a wrong citation and "90%" were refused
- "Limit: a number in words, such as "ninety percent", is not caught." | src/alertdesk/draft.py:58 | stub: "Vibration rose ninety percent." was accepted
- "Each machine is compared with its own normal." | src/alertdesk/models.py:26 | app on v2: the warm compressor C-201 shows None, five faulty machines show Alert
- "The last day is set against its first two weeks, so a compressor that runs warm stays quiet." | src/alertdesk/db.py:15 | app on v2, C-201 at 76 °C; pytest, test_baseline_catches_what_fixed_limits_miss
- "Five machines now show **Alert**." | tests/test_api.py:17 | done in the app
- "Eight machines with their readings, the change against normal, and the alert" | src/alertdesk/data.py:14 | counted on the page

## Not run

- The live address: this network refuses it. The Try it steps were done in a browser on a local copy.
- The Docker image: no Docker daemon here. The sentence about it was read in `Dockerfile` and `start.sh`.
- A real language model: the stub stood in for it.

## Pictures

- Pending: `docs/main.webp` (machines with v2 live and the draft for P-104) and `docs/after.webp` (release check of v4).

## Unsure

- Nothing left.
