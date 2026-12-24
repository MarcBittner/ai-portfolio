# Claims in the README and what backs them

Each line: the sentence, where the code is, what was run.

- "Four calls in us-east-1 would stop, because the target allows only two other regions." | web/src/rehearse.test.ts:24 | npm test: that test. Walked in the browser at 1360 and 390 px
- "read the six checks and press **Use this exception**" | web/src/rehearse.test.ts:105 | npm test: that test lists the six checks. Counted on screen
- "One question is left: S3 data events were off." | web/src/rehearse.test.ts:60 | npm test: that test. Walked in the browser
- "You get one policy update and two moves in a safe order, the accounts left out and why, and a script with an undo for each step." | web/src/rehearse.test.ts:186 | npm test: that test. The downloaded script was run with a stand-in aws command: each step and undo printed the expected call
- "Up to eight forbidden attempts, tried before and after the move" | web/src/sample.ts:82 | counted on screen: eight for an account under Production, six elsewhere
- "A new unknown keeps the account from moving until someone supplies the value or signs for it." | web/src/rehearse.ts:197 | npm test: asks for the tag; keeps a blind spot open; gives no go without a log
- "**analytics-lab** would lose one, and the app looks for a policy that closes the gap." | web/src/rehearse.ts:213 | npm test: proposes a policy that restores it and breaks nothing
- "It tries only the guardrails in the organization file." | web/src/rehearse.ts:126 | read the function: it filters the list of the loaded file
- "It is refused if another role could use it, if it opens a guardrail, or if it stops a call in another account." | web/src/exception.ts:120 | npm test: covers one role. In the browser the button is disabled while a blocking check fails
- "Where a rule denies a wildcard such as `s3:*`, the role is let off the whole rule, and the draft says so." | web/src/exception.ts:132 | npm test: shows the cost when a wildcard rule can only be lifted as a whole
- "**case-records-prod** would fail only on the day of a disaster, so no log shows it." | web/src/rehearse.test.ts:29 | npm test: that test: each call that stops comes from the recovery plan
- "The whole organization is replayed after every step, because a policy update reaches accounts that are not moving." | web/src/plan.ts:32 | npm test: is refused while a policy edit would break an account that stays where it is
- "The server has no route that accepts data" | tests/test_server.py:28 | pytest. In a full browser walk no request other than GET left the page
- "Allow at every level, Deny at any level" | web/src/iam.ts:196 | npm test: allows only when every level allows; lets a deny at any level win
- "10 policies per root, OU or account, and 10,240 characters per policy." | web/src/rehearse.ts:5 | compared with the AWS Organizations quotas, December 2026
- "a call that is in neither the log nor a recovery plan cannot be found." | web/src/rehearse.ts:170 | read the loop: these two lists are what is replayed
- "Files may be up to 40 MB unpacked." | web/src/Load.tsx:7 | loaded a 34 MB file of 90,000 records from .json.gz in under a second

## Numbers on the first screen, worked out by hand

Times are in `web/src/sample.ts`, in `TRAFFIC`.

- permits-portal-prod, 568 calls: portal-app 96+61+58+83+44+12+37 = 391, the shared deploy list 14+13+52+18+13+21+9 = 140, its six other lines 13+2+1+6+11+4 = 37.
- The wave, 2,725 calls: 568 + 724 + 570 + 289 + 412 + 162.
- Other accounts under approved-regions, 3,319 calls: 724 + 570 + 289 + 412 + 162 in the wave, 531 + 531 + 52 + 48 staying.
