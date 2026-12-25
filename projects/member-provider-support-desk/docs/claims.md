# Claims checked

- "The server keeps the chart back until identity is checked." | src/supportdesk/rules.py:107 | live demo: chart closed on the crisis contact, opened after Verify on the first call
- "A caller at risk is not held at the check." | src/supportdesk/rules.py:41 | live demo step 4: transfer recorded unverified, chart still closed
- "Records need a consent that names the recipient." | src/supportdesk/rules.py:72 | live demo step 3: "Blocked: no signed consent on file names Northside Family Practice"
- "A model draft gets a narrow check." | src/supportdesk/ai.py:18 | pytest rejected-draft cases; the two gaps follow from the digit comparison at ai.py:22
- "Signing asks for an edit or a check." | src/supportdesk/api.py:122 | live demo: signing unedited with no check written was refused, then accepted with a check

## Not run

- git clone, the venv line, pip install -e and uvicorn: the same dependencies were installed into a separate environment and pytest was run from the project folder; the Try it steps were done on the live demo.

## Pictures

pending

## Unsure

- none
