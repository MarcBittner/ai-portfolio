# Claims

- "A failed constraint removes an option." | src/optdesk/engine.py:46 | live page: Self-managed instances marked excluded
- "It cannot be recommended, whatever its score, and is listed last." | src/optdesk/engine.py:46 | test_knockout_option_never_recommended_even_with_top_score passes
- "Limit: who fails what is written by hand in the data, not worked out from the constraint text." | src/optdesk/data.py:39 | read data.py: knockouts lists
- "The summary's digit groups are checked." | src/optdesk/llm.py:65 | stub replied "Lambda scores 99": rejected, template shown
- "A reply with a group of digits that the template sentence lacks is replaced." | src/optdesk/llm.py:41 | same run
- "Limit: words are not checked, and "8.100" passes if 8 and 100 are there." | src/optdesk/llm.py:41 | stub replied in words: shown
- "A reply saying "Pick the self-managed one" passes." | src/optdesk/llm.py:41 | stub run
- "The radar gates list what is missing." | src/optdesk/engine.py:131 | live page: three reasons on the first item
- "Limit: the text is not judged, an empty list sent to the API counts as filled, and nothing is saved." | src/optdesk/api.py:74 | live page: "x" in three boxes cleared the item

## Not run

- Step 2: on the live page the slider was set to 40 by script, not dragged.
- The Run it block was not run as written; tests ran in a shared scratch virtual environment.

## Pictures

pending

## Unsure

none
