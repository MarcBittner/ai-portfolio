# Claims checked for the README

- "It reads E and the next four digits, needs at least one, and each must belong to the finding." | src/behaviorhunt/narrate.py:31 | check() with no id and with an unknown id: rejected. "[E1599] and [E15990]" and made-up words beside a real id: accepted, which is the stated limit. On the live demo a model answer with no id was not shown.
- "Each hunt runs four of the five checks, their points add up, and 5 makes a hunt lead." | src/behaviorhunt/hunt.py:145 | ran all three hypotheses: only priya reached hunt lead (8, 6, 8).
- "Each day from day 8 is judged against earlier days, plus what teammates start that same day." | src/behaviorhunt/hunt.py:171 | backtest() returned 276 person-days; learn(EVENTS, day) keeps earlier days and _team_new adds that day's.
- "It adds no new access points." | src/behaviorhunt/hunt.py:59 | dana scores 0 under the collection hypothesis, locally and on the live demo.
- "It replays fixed new access, hour and volume checks, not the rule text." | src/behaviorhunt/hunt.py:178 | read backtest(); it never reads the finding or the rule.
- "The reasons behind the score and up to six events for each" | src/behaviorhunt/hunt.py:38 | read _signal().
- "Dana also touched something new, but other engineers did too, so the score is 0 and the tag says "explained"." | src/behaviorhunt/hunt.py:145 | pressed the dana card on the live demo.
- "Adds that person's events to the hunt's baseline for this page." | src/behaviorhunt/graph.py:51 | pressed Mark as expected on priya: baseline went from 70 to 73 relationships and priya left the findings.

## Not run

Nothing in Try it was skipped. All steps were pressed on the live demo. The model answer there was rejected for citing no event, so an accepted model answer was not seen. The Run it block was run in a copy of the folder.

## Pictures

Pending. A script adds docs/main.webp and docs/after.webp later.

## Unsure

Nothing.
