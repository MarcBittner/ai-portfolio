# Claims

Local app: `uvicorn launch.api:app --port 8101`, walked with Playwright on the installed Chromium.

- "The review decides yes, partly or no." | src/launch/answers.py:67 | check() with claim "yes" on a tenant with open gaps: rejected "it claims 'yes' but the review says 'no'".
- "A model draft is shown only if its claim equals what the controls say: yes when all pass, no when none pass." | src/launch/answers.py:41 | pytest (test_bad_model_draft_falls_back, test_good_model_draft_is_shown) passed.
- "This checks the claim field, not the wording of the answer." | src/launch/answers.py:66 | check() accepted claim "no" with the text "Yes, every byte is encrypted."
- "Open gaps must be cited." | src/launch/answers.py:77 | Page button "Leaves the gap out": "Rejected: it leaves out the open gap: ADM".
- "A draft is rejected if it cites nothing, cites an outside control, or leaves out a failing one." | src/launch/answers.py:73 | Read the three branches; ran the "Leaves the gap out" button and pytest.
- "Digits are checked against the evidence." | src/launch/answers.py:80 | Page button "Invents a number": rejected for 7.
- "Each run of ordinary digits in an answer must appear somewhere in the findings' titles, evidence or fixes, or be 2." | src/launch/answers.py:80 | check() accepted "Within 2 days." on the KEY finding.
- "Numbers written as words pass, and so can digits recombined, such as a decimal." | src/launch/answers.py:81 | check() accepted "every seven days"; a second reader got a decimal through.
- "An unchecked restore fails the test." | src/launch/tenant.py:86 | recovery() on bank-ready with restore_tested False: "Failed: restored data was never checked."
- "A fast, unchecked restore still fails." | src/launch/tenant.py:94 | Same run (restore time 22 minutes).
- "Through the API, the main region itself passes." | src/launch/tenant.py:45 | review() with standby_region equal to region: DR passed.


## Not run
- The live address: this session's network refuses it, so no step was tried there.
- Model drafts from a real server: none was available. The draft path was run only through the tests' stand-in.

## Pictures
Pending: docs/main.webp and docs/after.webp are added later by a script.

## Unsure
- That the live address is up.
