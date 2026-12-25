# Claims checked for the README

- "The quote comes from the notes, not from the model." | src/pathways/discovery.py:56 | Local test endpoint returned lines for note 9 of 6 and for a skill named nonsense: both were dropped, and the shown quotes were the notes
- "The rules read first and the model reads second." | src/pathways/discovery.py:93 | The same reply read note 2 as another skill: the page offered "Use that reading" and kept the rules' skill. It gave note 1 another level: counted as agreed, not shown
- "Approval is refused while a gap is open." | src/pathways/planning.py:20 | Pressed Approve blueprint at once: nine problems listed. A request with the measure "x" on a covered need was approved, so the README states that limit
- "Course calls and roadmap scores are plain rules." | src/pathways/planning.py:37 | Read the calls on tab 3 and compared them with the printed limits
- "It works without a model." | src/pathways/discovery.py:102 | Ran with no endpoint: the page said "Keyword rules only (no model answer)". The note "Morale is low in the night team." came back as not read
- "The work item "Develop: Supervising AI agents" climbs from fourth to second." | src/pathways/planning.py:60 | Moved Differentiation from 2 to 5 in the local app and read the table
- "Gives a call on seven courses and ranks the work items by four weights you can move" | src/pathways/data.py:34 | Counted seven rows and four sliders on tab 3

## Not run

- The live address: blocked by the network here. Steps 1 to 5 were done on the app running locally without a model.
- A reading by a real language model: only a local test endpoint was used.

## Pictures

Pending: `docs/main.webp` and `docs/after.webp`.

## Unsure

None.
