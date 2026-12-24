# Claims, for the reviewer

Everything was run on a local copy with Python 3.11, because this session's network blocks the live address. "Browser" means Chromium against that local copy.

- "The agent proposes, the rules decide." | src/lifecycle_desk/engine.py:71 | Ran all eight releases: five proposals were overruled and the final verdict was the gate's each time. `decide` takes the release as its only argument.
- "A release that comes without language scores passes the language check." | src/lifecycle_desk/engine.py:77 | Emptied the language scores of a clean release and ran `decide`: promote, every check passed.
- "A good average does not hide a weak language." | src/lifecycle_desk/engine.py:78 | Browser: overall 0.85 passes the floor, zh is 0.06 and pt 0.05 below production, verdict rollback.
- "Limit: a drop of 0.03 or less passes, and no check looks at how small drops add up over several releases." | src/lifecycle_desk/engine.py:78 | Set zh to 0.81 against 0.84 in production: promote. The gate compares with one fixed production record.
- "A rollback needs a quality failure in a live release." | src/lifecycle_desk/engine.py:90 | Changed the stage of the rollback case to staging: hold.
- "Limit: a live release that is far over budget is held, not rolled back." | src/lifecycle_desk/engine.py:90 | Set the over-budget release to canary: hold, 1.52x the budget.
- "The score is worked out again on each page load." | src/lifecycle_desk/api.py:40 | Ran `python -m lifecycle_desk.evaluate`: gate 8/8, agent alone 3/8, exit 0. The page showed the same table.
- "Eight out of eight shows that the rules do what was meant, not how they would do on real releases." | src/lifecycle_desk/data.py:23 | Read: the labels are fields in the same file as the invented numbers.
- "On 8 labelled releases the gate is right 8 times and the agent alone 3 times." | src/lifecycle_desk/evaluate.py:12 | Browser: Gate 8/8, agent alone 3/8.
- "The agent proposes to promote it, and the gate overrules that with a hold: the release would cost 1.52 times its budget." | src/lifecycle_desk/engine.py:31 | Browser: 1,400,000 requests at $9.80 per 1000 is $13,720 against $9,000.
- "One region has not signed, and its reviewer is next on shift in 13 hours, so the verdict is hold." | src/lifecycle_desk/engine.py:17 | Browser: "next on shift in 13 h".

## Not run

- The Try it steps on the live address: this session's network refuses it. The same steps were done in a browser on the local copy, and the results in the README come from there.

## Pictures

- `docs/main.webp`: pending. Screen to take: the page as it opens, with the preloaded release.
- `docs/after.webp`: pending. Screen to take: Review summarizer v4 after Run the agent, with the overruled box and the reasons in view.

## Unsure

- None.
