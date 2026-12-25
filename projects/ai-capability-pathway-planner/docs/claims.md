# Claims checked for the README

Run: the Run it install and `pytest` (12 passed) in a copy of the folder, `python -m pathways` against a local test endpoint, and Try it steps 1 to 5 on the live address with a Playwright script.

- "The quote comes from the notes, not from the model." | src/pathways/discovery.py:56 | Local test endpoint returned lines for note 9 of 6 and for a skill named nonsense: both were dropped, and the shown quotes were the notes
- "The rules read first and the model reads second." | src/pathways/discovery.py:93 | The same reply read note 2 as another skill: the page offered "Use that reading" and kept the rules' skill. It gave note 1 another level: counted as agreed, not shown
- "Approval is refused while a gap is open." | src/pathways/planning.py:20 | Pressed Approve blueprint at once on the live address: nine problems listed. A request with the measure "x" on a covered need was approved, so the README states that limit
- "Course calls and roadmap scores are plain rules." | src/pathways/planning.py:37 | Read the calls on tab 3 and compared them with the printed limits
- "It works without a model." | src/pathways/discovery.py:102 | Local app with no endpoint: the page said "Keyword rules only (no model answer)" and "Morale is low in the night team." was not read. Test endpoint replying `{"choices":[]}`: HTTP 500
- "The work item "Develop: Supervising AI agents" climbs from fourth to second." | src/pathways/planning.py:60 | Moved Differentiation from 2 to 5 on the live address and read the table
- "Gives a call on seven courses and ranks the work items by four weights you can move" | src/pathways/data.py:34 | Counted seven rows and four sliders on tab 3

## Not run

- A second reader run against a model set up here: only the live address and a local test endpoint were used.

## Pictures

Pending: `docs/main.webp` and `docs/after.webp`.

## Unsure

Nothing.
