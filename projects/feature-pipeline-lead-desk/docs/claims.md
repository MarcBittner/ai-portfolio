# Claims and how they were checked

- "A model can raise a risk level, not lower it." | src/lead_desk/intake.py:34 | local app with a stub gateway: model said low on "court filing change", result stayed high; model said high on "change a button colour", result became high
- "The keyword rules run first." | src/lead_desk/api.py:74 | read the route; live demo with the box unticked answered "rules"
- "The rules match parts of words, so \"design\" contains \"sign\" and rates as high." | src/lead_desk/intake.py:13 | POST /api/intake "design a button" returned high, trigger "sign"
- "The model's wording is checked for numbers." | src/lead_desk/brief.py:39 | stub reply with changed numbers was rejected; a reply swapping 4 and 118 inside one sentence passed; a reply with 11.11 for 11 passed
- "A direct API call made before review can name the same person as both reviewers." | src/lead_desk/pipeline.py:81 | second reader: second_reviewer for T7 in build, then two advances, put Ben in both places
- "Open tasks ranked by people helped per engineer-day, and a pick for a budget of 1 to 60 whole days" | src/lead_desk/api.py:23 | second reader: 61 and 2.5 gave 422
- "The gates are plain code." | src/lead_desk/pipeline.py:40 | pytest; live demo refused T4 and T12 until fixed
- "The evidence is one button press." | src/lead_desk/pipeline.py:87 | live demo: Attach QA evidence sets the flag, no upload
- "The pick becomes T3, T5, T10, T6 and T12, and the other open tasks are listed as left out." | src/lead_desk/pipeline.py:108 | tradeoff(seed, 20) returned that pick
- "At 20 days a different set reaches more people." | src/lead_desk/pipeline.py:113 | brute force over every subset: 1,560,000 against 1,540,000 for the greedy pick

## Not run

- `tests/walk.py` was not run; a separate script clicked through the same buttons on the live address.
- The pip install line was run in a virtual environment on Python 3.13, not 3.11.

## Pictures

Pending. docs/main.webp and docs/after.webp are added later by a script.

## Unsure

Nothing kept.
