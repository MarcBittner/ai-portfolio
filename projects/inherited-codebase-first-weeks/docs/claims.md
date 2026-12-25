# Claims checked for README.md

- "Code decides the scan, plan and verdict." | src/firstweeks/api.py:43 | read; live
- "A patch is judged by what it charges." | src/firstweeks/pin.py:142 | live patches A, B, C
- "Today's rule and the patch run over the same recorded inputs, and a patch ships only when the differences are the requested ones." | src/firstweeks/pin.py:153 | ./run.sh eval 16 of 16
- "Patches are prepared, not generated." | src/firstweeks/pin.py:115 | read
- "The note has a filter." | src/firstweeks/note.py:31 | pytest test_note_validator_rejects_invented_numbers_and_promises
- "Three prepared repositories, in Rails, .NET and PHP" | src/firstweeks/companies.py:3 | live
- "Inputs: the patch check uses 112 combinations for the kennel, 60 for the dental lab and 90 for the marina." | src/firstweeks/pin.py:115 | live shows 112; others counted from the grids
- "Pasted names: more than 20,000 characters are refused, and lines after the first 2,000 are dropped." | src/firstweeks/api.py:17 | read
- "The first week has two fixes: committed passwords and a deploy command." | src/firstweeks/plan.py:8 | live

## Not run

- docker build: no Docker daemon here. `./run.sh` setup, test, eval and serve were run on a copy. All five Try it steps were run on the live address with Chromium.

## Pictures

pending

## Unsure

none
