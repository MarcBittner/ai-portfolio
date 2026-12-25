# Claims

- "With Clean draw loaded, press Verify draw. The decision is APPROVE, with a net release of $203,400." | src/drawverify/verify.py:75 | pressed on the live page: APPROVE, net release $203,400
- "The model is asked only about wording the rules cannot number. Rules look for a whole number followed by %, a count written "3 of 4", "not started" or "no work", or a word such as "complete" with no hedging word. Limit: the rules read words, not meaning, so "not complete" reads as 100% and "85.5%" as 5%." | src/drawverify/extract.py:17 | rules on "Framing is not complete." returned 100; sentences with a percent or fraction never reached the model on the live page
- "A model answer must be on a short list. The first run of digits in the reply must be 0, 10, 25, 50, 75, 90 or 100, so "50.7" counts as 50. Limit: the model's choice can still set the money for that line." | src/drawverify/extract.py:62 | stub replies: "42" and "none" left the line unresolved, "about 50 percent" and "50 to 75" gave 50, a null content raised TypeError
- "Code does the money in whole cents. For a raised claim the supported percent is the lower of claim and report, with the drawn percent as the floor. A line with a sentence left unread stays at the drawn percent. A raised claim more than 5 points above the report is flagged, and retainage of 10% is held back. Limit: this trusts the percent read from the report, mistakes included." | src/drawverify/verify.py:43 | live page: framing 99% against 85% was paid at 85% and flagged; retainage $22,600 on $226,000
- "A blocked draw needs a written reason to release. A missing or old inspection date and an unsigned lien waiver block the draw, and releasing the claimed amount needs a reason too. Limit: only the length is checked, 15 characters after trimming spaces, and verifying the same draw again lets it be released again." | src/drawverify/api.py:87 | live page: blocked release refused without a reason, then accepted; local run: the clean draw verified twice was released twice
- "The eval runs without a model. It scores the rule reader on labelled sentences and checks that planted defects are caught. Limit: the UNRESOLVED check has no planted defect, so switching it off still passes." | src/drawverify/evals.py:27 | python -m drawverify.evals --disable=UNRESOLVED exited 0; --disable=OVERCLAIM exited 1
- "Lists the last 50 releases on the server" | src/drawverify/db.py:63 | read the query; the log is one table for the whole server
- "After 300 verifications, new results cannot be released until the server restarts." | src/drawverify/db.py:39 | local run of over 300 verifications: releasing D301 returned 404

## Not run
- `docker build`: not printed, not run.
- This session could not reach the live address; the "live page" entries are the earlier session's. A second reader here walked the five steps on a local copy.
- Run it: run in a copy of the folder. The age limit of 14 days was checked at 21 days only.

## Pictures
pending: docs/main.webp and docs/after.webp are added by a script later.

## Unsure
none
