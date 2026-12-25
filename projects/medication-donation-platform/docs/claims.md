# Claims checked

- "One function judges a line." | src/medication_donation/rules.py:12 | both screen_donation and rule_evaluate call it; pytest 48 passed
- "A rule-rejected line cannot be approved." | src/medication_donation/service.py:245 | live demo step 3: rule-rejected lines show locked; read in code for other roles
- "Unchanged input records no new screening." | src/medication_donation/service.py:145 | read in code; pytest 48 passed
- "Sample messages are masked before storage." | src/medication_donation/phi.py:69 | live demo step 4: masked fields listed on each card; limits read in code
- "Each audit event carries the previous hash." | src/medication_donation/audit.py:17 | live demo step 5: chain valid; limits read in code
- "Compliance screening: eight checks per line, with a rule table for 50 states and the District of Columbia" | src/medication_donation/rules.py:21 | live demo: "8 checks" per line, 51 state rules
- "A rule table for 50 states and the District of Columbia" | src/medication_donation/state_rules.py:157 | /health: state_rules 51
- "Expiry tracking: groups active lines by days to expiry and searches a catalogue of 2,000 items" | src/medication_donation/catalog.py:19 | /health: skus 2000
- "The line shows as approved and 120 units become available." | src/medication_donation/seed.py:49 | live demo step 3: 120 units available

## Not run

- git clone, the venv line and pip install -e as printed: the same steps were run with uv in a copy of the folder. npm ci, the build, pytest (48 passed) and gunicorn on another port ran.

## Pictures

pending

## Unsure

- none
