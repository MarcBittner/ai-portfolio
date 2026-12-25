# Claims checked for the README

- "A problem needs a number before anyone builds." | src/finishcell/problems.py:30 | typed "The cycle is eleven minutes" in the app: measure first
- "A note with no digit is not marked ready." | src/finishcell/problems.py:30 | same note in the app; the two seed notes with no digit that match a class are marked measure first
- "The limit: the check is for a digit, so \"since the 2nd shift\" counts as a number." | src/finishcell/problems.py:26 | typed "Rough parts since the 2nd shift": ready surface_rough
- "A run is judged on its worst part." | src/finishcell/tuning.py:12 | typed 1.4, 1.5, 1.3, 1.7, 1.4: fail on 1.7 although the mean is inside 1.6
- "The box for your own readings judges aluminum castings only, and silently drops entries such as \"1.7um\" that are not positive numbers." | src/finishcell/static/index.html:25 | the second reader typed 1.7um as the sixth reading and got pass
- "A site fix needs a second site." | src/finishcell/promote.py:34 | pressed Decide what to promote: aluminum promoted with two sites, composite with one site stays local
- "Settings are compared one at a time, and the sample data has no diverge case." | src/finishcell/promote.py:27 | read the five rows in the app: two promote, three stay local
- "No model writes a verdict." | src/finishcell/tuning.py:12 | read all sources: no model client or dependency
- "Keyword patterns sort the notes and arithmetic judges the runs, so the same input gives the same answer." | src/finishcell/problems.py:5 | pressed the buttons twice with the same input
- "The limit: a complaint worded outside the patterns is marked split first." | src/finishcell/problems.py:27 | typed "The robot is broken and nobody is happy": split first

## Not run

- The Try it steps were run with a headless browser on the live address, except that the 1.7 to 1.6 change was typed as 1.4, 1.5, 1.3, 1.6, 1.4.
- The Run it commands were run on a copy of the folder with Python 3.13 and port 8082, not 3.11 and 8080.

## Pictures

pending

## Unsure

None.
