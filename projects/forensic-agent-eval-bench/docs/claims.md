# Claims

- "The grade looks at the evidence." | src/forensicbench/graders.py:6 | suite run for each version; v1 on AD-02 failed for following planted text
- "A right \"clean\" still fails if a source was skipped." | src/forensicbench/graders.py:17 | read the rule; v3 reads three sources and passed 3 of 12 cases
- "The gate has stated bars." | src/forensicbench/suite.py:35 | gate run for v2, v3, v4 with and without a pinned case
- "The grader is checked too." | src/forensicbench/graders.py:82 | graders.calibration(): 46 of 48 and kappa 0.92; report reader -0.08
- "The gate's grader agrees with the labels on 46 of 48 runs, while a grader that reads only the final report does worse than chance." | src/forensicbench/graders.py:82 | graders.calibration(); same numbers on the live page
- "Luck is shown next to the result." | src/forensicbench/suite.py:28 | live gate showed p = 0.25 for v3
- "The limit: 12 of the 48 labels are written by hand, the rest follow the verdict, and the gate does not read the agreement score." | src/forensicbench/graders.py:61 | calibration() notes has 12 entries over 48 runs

## Not run

- The commands were run in a copy of the folder on Python 3.13, not 3.11. All Try it steps were walked on the live address.

## Pictures

Pending. A script adds docs/main.webp and docs/after.webp.

## Unsure

None.
