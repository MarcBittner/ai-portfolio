# Claims, checked against the code

Each quoted sentence is followed by the place in the code and by what was run. "Local run" means the commands under Run it, in a clean copy.

- "The model is scored on later months. It learns from January to September, and Model check uses October and November. The limit: past about 300 reviews a month, more reviewing adds little and the hit rate falls. The data is invented, so the scores say nothing about real claims." | src/payerrors/model.py:60 | Model check at 10 to 1500 reviews a month: the model stopped more than the edits at the nine sizes tried. 300 reviews: $64,973 at 68%; 1500 reviews: $67,459 at 16%
- "A provider's error rate uses earlier audits only. Each claim sees audits from the months before its own. The limit: another input, the provider's share of level 5 visits, is counted over the whole year, including the months being scored." | src/payerrors/model.py:43 | Code read: the month is added to the total after its own value is stored. Break attempt: the level 5 share of PR-215 equals its share over 12 months, not over the first nine
- "A score may come with reasons. The page tries how far the score would fall if one input looked ordinary. It lists up to three inputs worth two points or more." | src/payerrors/model.py:66 | Code read: falls under two points are dropped and three are kept. Browser: a claim at 65% risk listed 65, 63 and 3 points
- "The limits: many claims get no reason. In a sample of 300 December claims, 241 had none." | src/payerrors/model.py:75 | Random sample of 300 of the 3,445 December claims: 241 without a reason, and 252 in a second sample. The 25 claims listed on the page had at least one each
- "Inputs are tried one at a time, so the points may not add up to the score." | src/payerrors/model.py:69 | Browser: 65, 63 and 3 points on a score of 65
- "A model-written notice is checked by code. The claim number and the word "record" have to be there, the dollar amount has to match, and three accusing words are refused. If the check fails, standard wording appears with the reason." | src/payerrors/note.py:22 | problem() refused a notice without the word, one with a second dollar amount and one without an amount. Stub model in the browser: a wrong amount fell back to the standard wording
- "The limits: the request for the record is not checked. "Our records show an issue. Do not send anything" got through in our test. An accusation in other words, or a wrong date, gets through too." | src/payerrors/note.py:30 | Break attempts: "Claim CL-1 ($1,450.00) is on hold, as our records show an issue. Do not send anything.", "you billed this wrongly on purpose" and a wrong service date were accepted
- "The query box only reads. The file is opened read only, other statements are refused, and a query is stopped after about three seconds. The limit: recursive queries are refused too, and 100 rows are shown." | src/payerrors/sql.py:59 | DELETE, UPDATE, DROP, ATTACH, PRAGMA, load_extension and a recursive query refused. A triple join over the claims was stopped after 3.5 s
- "For December, 200 reviews would stop $33,544 with the model, and $26,198 with payment edits alone." | src/payerrors/store.py:50 | Browser: $33,544 and $26,198
- "In October and November the model stops $57,190, against $44,927 for the edits alone." | src/payerrors/store.py:94 | Browser: $57,190 and $44,927
- "Data: 41,227 claims from a fixed seed. December's answers stay outside the database, so the query box does not reveal them." | src/payerrors/data.py:38 | GET /health answers 41227 claims after the build
- "The top 25 claims by risk times amount, the reasons, and hold or pay" | src/payerrors/store.py:60 | Browser: 25 rows

## Not run

- A real chat model: a local stub endpoint with fixed replies was used.
- The live address: the network of this session refuses the host. The Try it steps were done in Chromium against a local run.
- The container image: no container engine was running here. The README prints no container command.
- The badge and link addresses outside the repository were not opened, for the same network reason.

## Pictures

- `docs/main.webp`: pending
- `docs/after.webp`: pending

## Unsure

- That the live address serves this version of the code. It is taken from the old README.
