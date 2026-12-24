# Claims

- "Code decides whether a change passes." | src/rfota/api.py:90 | live: approving the risky change was refused with the failed rules
- "A canary must be seen." | src/rfota/domain.py:59 | evaluation row "offline robots hide the canary" was flagged
- "A wave is priced as if it fails completely." | src/rfota/domain.py:63 | live: 50% wave showed 185% of budget
- "A change is compared with the settings in the form." | src/rfota/domain.py:129 | with current soak 100 a proposed soak of 20 was blocked
- "It works without a model." | src/rfota/domain.py:147 | rule planner passed the four cases; with window 1 hour its proposal was blocked
- "43,200 minutes" | src/rfota/domain.py:17 | read: MONTH_MIN

## Not run

- Nothing in the Try it steps; they were run on the live address. Run it commands were run in a copy of the folder.

## Pictures

- Pending. docs/main.webp and docs/after.webp are added later by a script.

## Unsure

- None.
