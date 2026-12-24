# Claims in the README of factory-chat-spec-release

Numbers and strong sentences, where they come from, and what was run.

## Numbers

- "The price is now ¥23.00, over the limit of ¥22.50." | tests/test_api.py:39 | by hand: 21.50 + 1.50 = 23.00, limit 22.5 in the sample; 0.50 over on 1,200 pieces is ¥600; the page shows the same
- "The factory confirms, but adds ¥1.50." | src/specdesk/sample.py:42 | pressed the button twice, the reading shows "21.50 + 1.50 = 23.00"

Two more numbers on the first screens, worked out by hand: 1,200 x ¥21.50 = ¥25,800, and 800 pairs x (¥17.20 - ¥8.60) = ¥6,880.

## Sentences

- "A yes counts only if the rules know the words around it." | src/specdesk/remainder.py:34 | tried 33 factory replies, 12 client replies and 15 approvals with a catch; the first version let 37 through, now each is held, see tests/test_settle.py
- "A model's reading waits for a person." | src/specdesk/settle.py:137 | gave a model reading that would have hidden an unread message, and one that would have opened the gate; both stay on hold
- "Model readings are checked first." | src/specdesk/readings.py:16 | readings with a false quote, number, unit, field, list and huge number are refused in tests/test_settle.py
- "Model wording can be thrown away." | src/specdesk/drafts.py:105 | drafts that lose a value, add a number, name a budget or a cost are replaced, tests/test_model.py
- "A retry has the same request key and is not saved twice." | src/specdesk/erp.py:51 | lost answer, then retry, then the same with a restart in between, tests/test_api.py
- "a write names the version it was based on, so it cannot overwrite a colleague's edit" | src/specdesk/erp.py:51 | colleague edit before the write gives 409 and the record keeps the colleague's value

## Files

The server makes no file for download. The pictures in this folder are screens of the running container.
