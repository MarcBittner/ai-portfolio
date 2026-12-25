# Claims

- "The model writes the note; code decides who is flagged." | src/botdetect/detect.py:177 | Ran service.summary for both campaigns with no gateway: cases and flags unchanged.
- "Verdicts and scopes come from rules and a small classifier." | src/botdetect/detect.py:177 | Read run(); no model call in it.
- "The limit: the language model's text is shown even when a check on it fails, with a note of what failed." | src/botdetect/narrate.py:56 | Read validate() and note().
- "Cited ids and numbers are checked." | src/botdetect/narrate.py:56 | pytest.
- "The limit: 1, 2 and 3 are skipped, digits inside an `[acct:ID]` tag or inside the example ids are not listed, an id in another form and a number in words are not checked, and a real number used wrongly passes." | src/botdetect/narrate.py:60 | Read the two regular expressions.
- "Exemptions rest on what an account is." | src/botdetect/detect.py:22 | summary: 15 exempt, 4 unverified crawler claims not exempt.
- "The limit: an exempt account is not flagged whatever it does." | src/botdetect/detect.py:203 | Read the verdict loop: exempt wins.
- "The limit: every member of the scraper group gets the hard action." | src/botdetect/enforce.py:33 | propose S1 in both campaigns: 0 soft.
- "The hard action needs two kinds of link or a high anomaly score." | src/botdetect/enforce.py:33 | propose on campaign 2 C1: 28 hard, 17 soft.
- "The links and thresholds do not read the generator's labels." | src/botdetect/detect.py:60 | grep truth in detect.py: only Classifier.fit.
- "The limit: the classifier is trained on the labels of a third of campaign 1, so its campaign 1 scores are not independent of them." | src/botdetect/service.py:27 | evaluate.full(): trained_on "a labelled third of campaign 1".
- "For campaign 1 you see 523 accounts, 95 scored as unusual, 15 exempt and 108 flagged." | src/botdetect/service.py:136 | Run pipeline on the live page showed these.
- "Now 114 accounts are flagged, six of them legitimate." | src/botdetect/evaluate.py:7 | summary(2) flagged 114; evaluate.full() false_flags 6.
- "The two blocklists built from campaign 1 catch no abusive account in campaign 2." | src/botdetect/evaluate.py:76 | evaluate.full(): both blocklists tpr_c2 0.0.
- "Measured here: campaign 1 flags all 108 abusive accounts and no legitimate one." | src/botdetect/evaluate.py:7 | evaluate.full(): recall 1.0, false_flags 0.
- "Campaign 2 flags all 108 and 6 legitimate ones." | src/botdetect/evaluate.py:7 | evaluate.full(): recall 1.0, false_flags 6.
- "Approval of more than 100 accounts is refused as needing a second approver." | src/botdetect/enforce.py:66 | Read decide().
- "There is no second approver step, and no case in this data is that large." | src/botdetect/enforce.py:66 | Proposed every case in both campaigns: largest 60.

## Not run

- Try it steps 3 (Approve) to 5 on the live page: checked by calling the same functions locally, not clicked.
- uvicorn command: the app was driven through its Python functions and tests.

## Pictures

- Pending.

## Unsure

- Nothing.
- "Links: shared device, five or more signups from one mail domain in the same ten-minute window, rare targets in common, and groups of 5 to 120 accounts repeating downloads of one repo." | src/botdetect/detect.py:100 | Read build_edges().
