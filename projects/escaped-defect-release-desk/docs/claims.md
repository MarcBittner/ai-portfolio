# Claims and where they come from

- "A draft joins the suite only after an approve request." | src/releasedesk/api.py:80 | POST approve before drafting answered 409 (tests/test_api.py); the suite total went from 94 to 98 minutes only after approve
- "The draft lines from a model are checked before use." | src/releasedesk/llm.py:28 | pytest draft tests passed; a local stub endpoint gave a passing reply
- "A draft is refused if it has digits that were not sent, if its THEN line has a listed failure word, or if it shares fewer than three longer words with the text sent." | src/releasedesk/llm.py:28 | read check(); pytest passed
- "Approving without a draft is refused, and Reject drops the draft." | src/releasedesk/api.py:87 | tests/test_api.py approve without draft gave 409; read the reject branch
- "Limit: there is no sign in, so the app does not check who is approving." | src/releasedesk/api.py:81 | read api.py: the only identity is the sid cookie
- "Pattern rules replace the email addresses and phone numbers in the sample reports." | src/releasedesk/signals.py:19 | the sent text for the Android group showed [email] and [phone] in Chromium
- "Report texts pass through them before they are shown or sent to a model." | src/releasedesk/signals.py:83 | read view(): report text is redact(s[5]); prompt_for uses those reports
- "Limit: other forms can get through, such as a short number or one split by slashes." | src/releasedesk/signals.py:21 | redact("555-0148") and redact("415/555/0148") came back unchanged
- "Limit: a number written as words passes, and a reply in an unexpected JSON shape can end in a server error." | src/releasedesk/llm.py:65 | stub reply with "thirty seconds" passed; stub replies [1] and {"choices":null} raised AttributeError and TypeError
- "The wording of a draft does not decide GO or HOLD." | src/releasedesk/gate.py:55 | read plan(): it reads the approved test's component and report group, not its text
- "Limit: approving a vague draft clears the criterion as well as a precise one would." | src/releasedesk/gate.py:56 | approved the template draft in Chromium; the release went from HOLD to GO
- "On the 16 reports it shows 100% precision and 78% recall." | src/releasedesk/signals.py:54 | ran accuracy(cluster()): precision 100, recall 78, 16 reports in data.py
- "One ticket uses different words for the same fault and is left alone." | src/releasedesk/data.py:78 | cluster() left T-114 on its own; its hand label is android-push
- "Pick a release and a time budget. Shows GO or HOLD, four release criteria, risk for changed or reported components, and the tests run and not run, with a reason for each" | src/releasedesk/gate.py:62 | read plan(); saw the four criteria in Chromium
- "Drag Test time budget down to 20." | src/releasedesk/static/index.html:42 | set the slider to 20 in Chromium: HOLD, critical paths cut BR-01, DA-01, DA-02, IO-01, SI-02
- "Drafting is capped for each visitor cookie, and Reset does not lift the cap." | src/releasedesk/api.py:71 | the 21st draft request answered 429, and again after POST /api/reset
- "A test that is critical, approved or on a changed component is added if it still fits the budget." | src/releasedesk/gate.py:36 | read the selection loop

## Not run

- The Try it steps on the live address: this session's network refuses that host. All five were run in Chromium against a local server.

## Pictures

- Pending. docs/main.webp and docs/after.webp are added later.

## Unsure

- None.
