# Claims

Line numbers are in this project's files. "App" means the live address driven with a browser script; "local" means the code called in Python.

- "The agent stops when it runs out of ideas." | src/delivery_console/gen.py:178 | app: Quill showed "The agent is stuck"
- "The limit: your hint is matched by keywords, so "do not use a secret mount" also unblocks it." | src/delivery_console/gen.py:14 | local: that hint gave stuck False
- "Apply waits until no check fails." | src/delivery_console/pipeline.py:22 | app: Quill step 3 showed waiting; ./run.sh test 36 passed
- "An approval is tied to one plan." | src/delivery_console/pipeline.py:30 | ./run.sh eval: apply_refused_on_changed_plan true
- "The limit: there is no login, the name is free text, and the guided buttons approve for you." | src/delivery_console/static/index.html:117 | app: buttons 2, 4, 5 and 6 showed applied "after approval by platform lead"
- "A smoke test follows the release." | src/delivery_console/deploy.py:39 | app: Tidewater passed review and failed S2
- "A model may suggest or word, and code checks it." | src/delivery_console/explain.py:40 | ./run.sh test; read the three checks
- "All 19 checks pass, the button approves for you, and the smoke checks pass." | src/delivery_console/checks.py:104 | app: Marlow showed 19 of 19
- "19 checks on the Dockerfile, infrastructure code and pipeline, with the files" | src/delivery_console/checks.py:104 | app: review table listed D1 to D6, T1 to T10, W1 to W3
- "19 broken versions of the files, to see that the checklist catches them" | src/delivery_console/evaluate.py:27 | app: Eval showed 19/19
- "Diagnosis: six failure signatures; only the health path one has a code fix." | src/delivery_console/deploy.py:66 | read SIGNATURES
- "six failure signatures; only the health path one has a code fix." | src/delivery_console/deploy.py:66 | read SIGNATURES
- "Eval: 21 labelled facts, the 19 broken versions, 10 sample logs and agent and approval cases." | src/delivery_console/evaluate.py:16 | app: Eval showed 21 fields, 19/19, 10 logs
- "21 labelled facts, the 19 broken versions, 10 sample logs and agent and approval cases." | src/delivery_console/evaluate.py:16 | app: Eval showed 21 fields, 19/19, 10 logs
- "Four tests, a log and a proposed fix" | src/delivery_console/deploy.py:39 | app: S1 to S4 shown

- "The checklist cannot see the health path of a target group owned by the customer, and this test does." | src/delivery_console/checks.py:90 | app: Tidewater passed review and failed S2

## Not run

- Try it steps 1 to 5 and the eval button were done on the live address with the model box unticked. The model path was read, not run against a real model.
- The Run it block was run in a copy of the folder.

## Pictures

Pending: docs/main.webp and docs/after.webp are added later by a script.

## Unsure

- None.
