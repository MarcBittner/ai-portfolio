# Claims

- "Customer standards live in a text template." | src/pkgdesk/standards.py:40 | saved edited YAML in tests/test_core.py and on the screen; the engine re-ran
- "Voltage, drop limit, derating, tag pattern, sheet prefix and extra rules come from YAML that you can edit on screen." | src/pkgdesk/standards.py:47 | local app, tab 2; pytest 16 passed
- "Delivery waits for five checks." | src/pkgdesk/state.py:98 | local app: Deliver refused for unconfirmed standards, open tags and the split rule, delivered once clear
- "Standards confirmed, a resolved tag on each feeder, lengths present, feeders sized and no blocking rule hit." | src/pkgdesk/state.py:98 | read of the check list; refusal messages seen on the screen
- "A feeder that does not fit is reported with a reason." | src/pkgdesk/engine.py:45 | test_unsizable_feeder_is_reported_not_guessed passed
- "If no breaker is large enough, or no conductor fits within the allowed parallel runs, the row is marked unsized." | src/pkgdesk/engine.py:45 | read engine.size; pytest passed
- "Saving new standards withdraws the confirmation." | src/pkgdesk/state.py:46 | test_editing_standards_reopens_gate_and_changes_output passed
- "A voltage, drop limit, derating or number of parallel runs outside its allowed range is refused with the reason, and the old template stays." | src/pkgdesk/standards.py:61 | test_bad_yaml_returns_422_and_keeps_old_standards; range check read
- "three invented projects" | src/pkgdesk/bim.py:5 | local app project list

## Not run
- Live address: there is none that answers (404 "no such demo" on 12-24), so the Try it steps were walked on a local copy.

## Pictures
pending: no live address to take them from

## Unsure
none
