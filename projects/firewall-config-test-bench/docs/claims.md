# Claims in the README

- "Four syntaxes become one rule model." | src/fwbench/parsers.py:342 | ran the four lab configs: each parsed to rules and was matched by the same engine (7, 8, 8, 7 passes of 8)
- "A recognised condition casts doubt instead of deciding." | src/fwbench/parsers.py:180 | added a time-range before log: kept as doubt; the Check Point lab time object turned a result into CHECK; "log inactive" and "negate-destination yes" were lost, as the limit says
- "Doubt shows as CHECK when it would change the action." | src/fwbench/engine.py:33 | lab: the time-window rule turned one Check Point result into CHECK; an "Ask" action on Check Point passed as deny, as the limit says
- "The rule-order check compares pairs of rules." | src/fwbench/engine.py:64 | Cisco lab config: line 14 reported as partly undone by line 11; moving it gave 31 pass
- "The summary reads "31 pass, 0 fail, 1 to check"." | src/fwbench/lab.py:14 | pressed the move button on the live address: summary showed 31 pass, 0 fail, 1 to check

## Not run
- The Docker build. The five Try it steps were run on the live address by an earlier session. Run it was not run with a fresh pip install for this project.

## Pictures
- pending

## Unsure
- none
