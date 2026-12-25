# Claims checked for README.md

- "A note's change is checked against its words." | src/buydesk/notes.py:47 | notes.check with a second product or none raises; "Cherry tomatoes" returned TOMR
- "A model or a rules parser proposes one change, and code keeps it if the note has a word for that one product, the number appears in it, and the number is in range." | src/buydesk/notes.py:49 | python -m buydesk.evals: a number the buyer never wrote is refused
- "Cherry tomatoes read as Roma tomatoes, "12.5%" can pass as 5, and direction and kind are not checked." | src/buydesk/notes.py:49 | second reader ran both inputs; notes.check accepted a flipped sign
- "A count older than 36 hours blocks approval until a count is confirmed." | src/buydesk/forecast.py:55 | TestClient: SPIN decide 409 held, then /api/count 160 released it
- "An order that differs from the proposal is refused without one of six reasons." | src/buydesk/desk.py:46 | TestClient: BANA 1 without reason 409, with "other" 200
- "A quantity larger than can sell within shelf life needs a second yes that accepts the waste risk." | src/buydesk/desk.py:49 | TestClient: RASP 50 twice 409, with accept_waste true 200
- "The limit: the sample data marks them by hand, and only sweet corn has any." | src/buydesk/data.py:28 | read ITEMS

- "Shows the last 30 approvals, overrides, applied notes and counts, newest first" | src/buydesk/desk.py:38 | second reader: after 35 counts the log showed 30

- "Days late may be written as a word up to five." | src/buydesk/notes.py:22 | second reader: "two days late" was kept as 2

## Not run

- none of the Try it steps: all five were run on the live address with Chromium (the note used was the default avocado one)

## Pictures

pending

## Unsure

none
