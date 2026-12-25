# Claims

- "A model's column pick is checked." | src/partnercfg/mapping.py:115 | live app Cedar draft; pytest 20 passed
- "It is kept when the column exists, is not already used and passes a test on its first six values." | src/partnercfg/mapping.py:119 | read of propose
- "Business terms do not come from the model." | src/partnercfg/views.py:100 | draft_config writes fixed terms
- "A second person must approve a new version." | src/partnercfg/views.py:135 | approver equal to author is refused in code; pytest passed
- "Misreading some eligibility fields blocks a version." | src/partnercfg/mapping.py:160 | live app refused v3 on cedar hire_date
- "A settings file is refused with a list of problems when a required field is left out or set to TODO, or when it has an unknown section, field mapping, product or eligibility rule." | src/partnercfg/engine.py:45 | read of validate; pytest passed
- "A run can be activated when it has rows and the rejected share, rounded to three places, is at most 0.2." | src/partnercfg/engine.py:208 | read reject_rate <= 0.2; live app Northfield 1 of 8 ready
- "Scores three versions of the drafting instructions and records promote decisions" | src/partnercfg/data/prompts.yaml:1 | live app table listed v1, v2, v3

## Not run
- none of the Try it steps: walked on the live address on 12-24

## Pictures
pending

## Unsure
none
