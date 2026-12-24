# Claims

- "Code decides what is ready." | src/change_desk/catalog.py:75 | printed every card's status and gaps; pytest passed
- "A plan is held to two limits." | src/change_desk/plan.py:20 | live page, Delivery lead's ask: blocked, slots 4 of 3, support 23 of 14
- "The app only reports this; it releases and records nothing." | src/change_desk/api.py:45 | read every route
- "A model draft is checked before it is shown." | src/change_desk/llm.py:56 | check_note tried with "Release S1, S4 and S6: saves 100 hours.", "three thousand hours", "Support needs 100 hours." (all passed) and "Saves 12 hours" (rejected)
- "The code's note stands in for a missing model." | src/change_desk/api.py:54 | live page showed the offline-tier line; local run showed no gateway configured
- "there is no sign-in and nothing is saved." | src/change_desk/api.py:45 | read every route
- "Six solutions with their status" | src/change_desk/catalog.py:17 | live page: 6 rows
- "uptime and evaluation score (where there is one) for three live solutions" | src/change_desk/catalog.py:44 | live page: 3 rows

## Not run

- None of the five Try it steps: all were walked on the live address with Chromium on 2026-12-24. No model draft was seen there: the gateway answered from its offline tier.

## Pictures

- Pending, a script adds them.

## Unsure

- Nothing.
