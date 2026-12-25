# Claims

- "Code compares a model scorecard with its own answer before calling it verified." | src/gate/domain.py:135 | read verify(); live model reply citing wrong turn ids was rejected
- "The code reads with keyword patterns, so "I am not forklift certified" reads as certified." | src/gate/domain.py:33 | detect('forklift', ...) returned met
- "The cited turns are the first candidate turn that answers each criterion, so a later correction is not seen." | src/gate/domain.py:115 | read truth(): break at first hit
- "A rewording such as "When were you born?" passes." | src/gate/domain.py:19 | BAN patterns do not match it
- "Code asks for a short text and does not read it." | src/gate/domain.py:163 | stub gateway with an unrelated summary was verified
- "A model reply with the wrong value types can also fail the run with an error instead of falling back." | src/gate/domain.py:151 | stub gateway: met=5 and evidence=[{}] raised TypeError
- "Six invented calls for two clients" | src/gate/domain.py:47 | live page
- "Six hand-made wrong scorecards to try against the checks" | src/gate/domain.py:200 | live page: all six rejected
- "Some dodges slip through: \"Can I get back to you about nights?\" reads as yes." | src/gate/domain.py:44 | second reader ran it: nights read as met

## Not run

None. The five Try it steps were run on the live address with Chromium; install, tests (16 passed), eval gate and serve were run on this machine.

## Pictures

Pending.

## Unsure

Nothing.

- "Scores a call with keyword rules and shows the checks; a call with nothing to score gets none" | src/gate/engine.py:40 | live page: Call ended before any answer showed no checks
- "A must-have the patterns cannot read is neither met nor failed." | src/gate/domain.py:112 | read truth(): no hit goes to unknown
