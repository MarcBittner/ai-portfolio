# Claims, checked against the code

Each quoted sentence is followed by the place in the code and by what was run. "Local run" means the commands under Run it, in a clean copy.

- "Ready is worked out from the records. The status comes from authorizations, record counts, tests, training and workflow steps each time the page asks. The limit: those records are only as true as the clicks behind them. Reload sets the counts equal, and most tests pass on the second run." | src/emrwave/engine.py:60 | Local run: statuses change after each fix. Break attempt: retest of the failed claim test on Alder Creek passed at once with nothing else fixed; reload copies the old count
- "The server refuses to take an unready clinic live. The call answers with the open blockers, whatever the page shows." | src/emrwave/engine.py:239 | Go-live tried on the six clinics: five refused with their blockers
- "The limits: the date is not checked, so Cedar Point can go live at once although its wave date is 2027-02-01." | src/emrwave/engine.py:234 | go_live() reads no date. Cedar Point went live on a fresh sample, with wave date 2027-02-01
- "A rescheduled procedure outside the 14 day window stops blocking, although its authorization is still missing." | src/emrwave/engine.py:56 | Break attempt: after Reschedule, Birch Hollow went live with the fault still on the procedure
- "An authorization has to fit the procedure. It counts when it is in the new EMR, has the same procedure code and is valid on the day. Copying is refused for the other faults. The limit: a typed approval number is accepted from four characters up and is not checked with an insurer." | src/emrwave/engine.py:16 | copy-auth on a missing, an expired and a wrong-code authorization: three refusals. Break attempt: approval number "junk" was accepted
- "A local exception needs a written reason. Ten characters is the minimum, and ultrasound notes get no exception. The limit: the app checks the length of the reason and not its sense." | src/emrwave/engine.py:227 | Browser: empty reason refused. Ultrasound exception with a long reason refused. Break attempt: ten times the letter x was accepted
- "One is Ready, and Procedures at risk reads 7." | tests/test_desk.py:26 | Browser after reset: 6 clinics, 1 ready, 7 procedures at risk
- "The last 12 decisions, newest first" | src/emrwave/engine.py:99 | Read in the code; browser shows newest first

## Not run

- The live address: the network of this session refuses the host. The Try it steps were done in Chromium against a local run.
- The container image: no container engine was running here. The README prints no container command.
- The badge and link addresses outside the repository were not opened, for the same network reason.

## Pictures

- `docs/main.webp`: pending
- `docs/after.webp`: pending

## Unsure

- That the live address serves this version of the code. It is taken from the old README.
