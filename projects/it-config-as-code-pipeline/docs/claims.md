# Claims

## Sentences

- "Code decides, the model only writes the notice." | src/itcac/review.py:75 | checks run with no gateway set; a 12 letter rollback note of a's gave ready
- "The notice is checked." | src/itcac/narrate.py:16 | "Affects 900. Undo." rejected; "It is perfectly safe. Revert to undo." and "Affects nine hundred people; restore." passed
- "A blocked change is not merged." | src/itcac/pipeline.py:37 | merge of the sharing request gave 409; approving as the author gave 409; changing the author field to zed was accepted
- "Lockouts are counted before rollout." | src/itcac/review.py:59 | security keys request showed 3 of 12; a one day grace period gave ready with no count
- "A staged change leaves settings alone." | src/itcac/pipeline.py:53 | merged pr-41 for the pilot; the admin factor in Git stayed push
- "Evaluation: 17 labelled pull requests and the planted console edits." | src/itcac/evaluate.py:8 | ran `python -m itcac.evaluate`: 4, 3 and 10 cases, all right
- "The checks cover ten settings across Okta, Jamf, Intune and Google Workspace." | src/itcac/estate.py:8 | counted the SETTINGS keys, ten

## Not run

- A real model gateway locally: none here. Explain to non-engineers was run on the live page.

## Pictures

pending

## Unsure

none
