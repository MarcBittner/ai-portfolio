# Claims

- "Code decides pass or fail." | src/drill/engine.py:60 | ran the app; board states and checks came from score()
- "The limit: the drills are prepared records, and nothing is measured live." | src/drill/engine.py:35 | read the DRILLS list; no import reads any monitoring
- "A summary is compared with the drill before signing." | src/drill/ledger.py:40 | app and tests: signing runs narrative.verify
- "Code checks its numbers, result word, service name, stated comparisons and claims of verification." | src/drill/narrative.py:56 | the refused-summaries panel showed these reasons
- "The limit: some false statements and some wrong numbers can pass." | src/drill/narrative.py:56 | verify() returned no problem for "Recovery took 240 minutes" and "ten minutes, and nothing is wrong" on DR-042
- "A model draft that fails a check is replaced." | src/drill/narrative.py:96 | tests/test_core.py fake gateway draft was refused and source stayed code
- "The limit: you can edit that box, and only the same checks apply at signing." | src/drill/ledger.py:40 | read sign(); the textarea value is what is posted
- "The reviewer's name must differ from the operator's." | src/drill/ledger.py:34 | app refused L. Brandt
- "Capital letters and outer spaces are ignored." | src/drill/ledger.py:34 | tests sign with "r. okafor" was refused
- "The limit: there is no sign-in, and a different spacing of the same name is accepted." | src/drill/ledger.py:34 | sign() accepted "R.Okafor" and "R Okafor" for operator "R. Okafor"
- "A changed record that is not rehashed shows." | src/drill/ledger.py:66 | pressed Try to edit history; caught at record 1
- "The limit: whoever recomputes hashes can hide an edit, removing the newest record goes unnoticed, and reset clears the log." | src/drill/ledger.py:66 | removed the last record, verify_chain said intact; api.py reset clears records
- "The page opens on drill DR-042, which took 305 minutes to recover against a target of 240." | src/drill/engine.py:40 | opened the app; DR-042 showed 305 / 240 min
- "Two times are compared with the service's targets, restored records with the expected count, and the checksum result must be a match." | src/drill/engine.py:58 | read the four checks; the app showed them
- "The log is shared by visitors." | src/drill/api.py:14 | one Ledger object for the app
- "Five lab services, each with its latest drill, targets and state" | src/drill/engine.py:10 | the board showed five rows
- "Four checks, with the evidence for each and the fixes for any that failed" | src/drill/engine.py:60 | the DR-042 table had four rows
- "Four misleading summaries and why each is turned down" | src/drill/narrative.py:71 | the panel listed four
- "3. Type another reviewer and press it again." | src/drill/ledger.py:44 | clicked through; refused for owner and date
- "It is refused until you fill in Action owner and pick a Due date after 1 December 2026, the demo's today." | src/drill/ledger.py:46 | read the date check; signed with 2026-12-15

## Not run

- Live address: refused by this session's network, so the Try it steps were run on a local server of the same code.
- A real model gateway: not available; the model path was run against the test fake.

## Pictures

Pending. A script adds them.

## Unsure

Nothing.
