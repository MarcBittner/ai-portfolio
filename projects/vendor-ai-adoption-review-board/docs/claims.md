# Claims, for the reviewer

- "**Code decides what counts as a finding.**" | src/vaarb/session.py:42 | findings() calls engine.check only; a sample with sso_scim set to the text "false" gave no finding
- "**The model's digits are checked.**" | src/vaarb/llm.py:49 | read grounded() and explain(); tests pass; live Explain showed a model sentence with its label
- "**One name cannot sign off a wide go-live.**" | src/vaarb/session.py:53 | live: Approve on the acquired-crm-integration go-live card gave "blocked: 5 integrations are affected"
- "**A fix is applied only after approval.**" | src/vaarb/session.py:69 | live: Apply before Approve gave "approval required before apply"; Approve then Apply cleared the finding
- "Six requests load and nine findings appear, highest priority first." | src/vaarb/engine.py:86 | live, sample main
- "A short sentence appears with a label saying what wrote it." | src/vaarb/llm.py:65 | live Explain on the pilot card

## Not run
- The Docker image was not built.

## Pictures
- pending

## Unsure
- none
