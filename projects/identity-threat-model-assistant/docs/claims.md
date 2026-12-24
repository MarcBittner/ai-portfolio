# Claims checked for README.md

- "The page says BLOCK and lists 7 threats, each with the sentence that raised it." | src/itma/model.py:25 | Pressed the first button on localhost: BLOCK, 7 threats apply
- "An empty box is refused." | src/itma/model.py:50 | Pressed Plan with an empty note; page showed: name the ticket and owner
- "Matches your design text, or a sample, against 12 identity threats" | src/itma/data/threats.json:1 | health and library endpoints; test asserts 12
- "Rules decide the threats and the gate." | src/itma/model.py:25 | Fake gateway returned a suggestion; it did not change the threat list or gate
- "so "Admins do not redact anything" counts as a redaction control." | src/itma/model.py:32 | threat_model on 'Admins do not redact anything; all commands are logged.' marked T03 designed
- "The match is on wording, so "Admins do not redact anything" counts as a redaction control." | src/itma/model.py:32 | Same run
- "The model can add one suggestion, and it must quote the design." | src/itma/model.py:81 | Fake gateway: invented quote rejected; 'Moon is made of cheese' with a real quote accepted
- "The quote needs four words or more that appear in your text once both are lowercased and punctuation becomes spaces, so a cut-off end word still matches." | src/itma/model.py:82 | Read the code; a quote not in the design was rejected
- "A suggestion sharing 70% of the words of a listed threat's title is rejected." | src/itma/model.py:87 | pytest test_model_draft_must_quote_the_design_and_be_new
- "The server wants at least 8 characters, not counting spaces at the ends, to mark it planned, verified or accepted." | src/itma/model.py:8 | Read the code; verified with note xxxxxxxx was accepted, blank note raised
- "Open or planned high threats block the release." | src/itma/model.py:55 | pytest test_gate_needs_verified_high_and_owned_medium; after verifying T01 the gate stayed BLOCK
- "So does any open threat of lower severity." | src/itma/model.py:56 | pytest gate test; code read
- "Accepting the risk with a note unblocks a threat without evidence." | src/itma/model.py:53 | second reader accepted one threat of seven and the page still said BLOCK
- "Once nothing else blocks, the page says SHIP WITH ACCEPTED RISK." | src/itma/model.py:58 | pytest gate test; second reader accepted all 7 and got SHIP WITH ACCEPTED RISK
- "A design that matches no trigger gets SHIP with zero threats, so read that as "not recognised"." | src/itma/model.py:66 | POSTed 'The cafeteria menu changes every week.': no items, SHIP
- "six designs were used while writing the rules and score 100% precision and recall." | src/itma/data/designs.json:2 | python -m itma.evaluation: dev 1.0 and 1.0; that they were used while writing is the split label in the data
- "Four more are marked held out: 100% recall and 71% precision, with two false alarms." | src/itma/evaluation.py:28 | python -m itma.evaluation: holdout_precision 0.714, recall 1.0, extras T04 and T02
- "`python -m itma.evaluation` exits 1 if precision or recall on the first set drops below 0.9." | src/itma/evaluation.py:9 | Read the code and ran it (exit 0)
- "Anyone who has a model's id can read its tickets and change its statuses." | src/itma/api.py:80 | Changed statuses with only the id
- "one request with a 110-token cap, run in the background." | src/itma/api.py:92 | Read the code; request seen by the fake gateway
- "If a gateway that is not marked offline replies with null content, the job never finishes and the page gives up waiting." | src/itma/api.py:101 | Fake gateway sent content null; job stayed pending. The page's give-up loop was read, not waited out
- "design text is 20 to 4,000 characters." | src/itma/api.py:24 | pytest test_unknown_ids_and_short_text; maximum read in code

## Not run

- Try it on the live address: this session's network refuses it. The steps were run on localhost; the model button was tried with no gateway in the browser and with a fake gateway by HTTP.

## Pictures

Pending: `docs/main.webp` and `docs/after.webp` are added later by a script.

## Unsure

None.
