# Claims

- "The model only proposes." | src/gate/engine.py:46 | tests with a stand-in gateway; live app "Ask the model first" showed a rejected answer
- "Its answer must give each page of the run one of three actions." | src/gate/domain.py:100 | bad proposals skip-a-page and invented-page rejected
- "An accepted answer matches the built-in rule page for page." | src/gate/domain.py:108 | verify read; pull-everything rejected on the live app and in pytest
- "A served price must match the source." | src/gate/domain.py:104 | live app: keep-changed-price rejected, p-104 shows 14.00, source 12.00
- "A cached copy older than 48 hours is not served." | src/gate/domain.py:106 | serve-expired-cache rejected in pytest
- "A missing price feed gets no automatic call." | src/gate/engine.py:32 | live app: no-source case showed "No change proposed"
- "The model is not asked and there is nothing to approve." | src/gate/engine.py:32 | test_abstain_has_nothing_to_approve passed
- "A checked model answer is labelled." | src/gate/engine.py:52 | live app showed tier and model name with the rejection reason
- "For a case with known prices, if no model is configured, the gateway cannot be reached, or the model replies in plain text with no JSON object, the built-in answer is shown and the page says so." | src/gate/engine.py:60 | pytest with a stand-in gateway and without one

## Not run
- none of the Try it steps: all walked on the live address on 12-24

## Pictures
pending

## Unsure
none
