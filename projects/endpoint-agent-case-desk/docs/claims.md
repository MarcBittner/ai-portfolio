# Claims

- "The model does not choose the diagnosis." | src/casedesk/diagnose.py:93 | ran diagnose with no model set; findings came from the rules
- "Six fixed rules and a stopped-service fallback match log lines and quote up to three per pattern." | src/casedesk/diagnose.py:4 | counted RULES (6) plus STOPPED; tests compare evidence lines to the log
- "A rule matches words, so a Bitdefender line saying it "did not quarantine" RmmAgent.exe still matches." | src/casedesk/diagnose.py:8 | diagnose("Bitdefender did not quarantine RMMAgent.exe") gave av-quarantine
- "A model draft is checked before you see it." | src/casedesk/ai.py:57 | fake endpoint and test drafts went through problem()
- "It must contain the device's short name, such as FS01, and a word such as approve or confirm." | src/casedesk/ai.py:14 | test_bad_model_drafts_are_replaced, 20 tests passed
- "It is dropped for a few patterns: phrases such as "is fixed", and some command forms such as `Get-Service`." | src/casedesk/ai.py:16 | test_bad_model_drafts_are_replaced and reading the two patterns
- "The check is narrow: "was fixed" gets through." | src/casedesk/ai.py:16 | problem("FS01 was fixed, please confirm.") returned no fault
- "A template stands in when the model is missing." | src/casedesk/ai.py:61 | pointed LLM_GATEWAY_URL at a closed port; got the standard template
- "Some faults, such as a malformed endpoint address or a reply that is cut off or oddly shaped, can still cause a server error." | src/casedesk/ai.py:46 | fake endpoint answered {"choices":[]}; reply route answered 500
- "Closing needs a named cause and a written result." | src/casedesk/desk.py:105 | resolve with C-1049 and with 19 characters refused
- "The server refuses a case with no finding, or a result under 20 characters." | src/casedesk/desk.py:110 | 19 characters refused, 20 accepted
- "It does not judge whether the text is true, and the fallback "service is stopped" counts as a finding." | src/casedesk/desk.py:110 | resolved with 20 letters x; read diagnose fallback
- "The queue lists nine cases, urgent first, and a banner says the same fault hit 3 partners." | src/casedesk/desk.py:58 | pressed Reset sample data on the live page
- "You see that security software quarantined the monitoring agent, the log line that shows it, two commands to run and three fix steps." | src/casedesk/diagnose.py:6 | Run diagnosis on C-1041 on the live page
- "A defect report counts 3 partners and lists their cases and the matching log lines." | src/casedesk/desk.py:97 | Escalate to development on C-1042 on the live page
- "Appears when one rule matches cases from 3 or more partners" | src/casedesk/desk.py:49 | live page banner and test
- "The app does not send it." | src/casedesk/api.py:83 | read the source; no mail code
- "A model call sends the case number, device, subject, finding and fix steps, not the log lines." | src/casedesk/ai.py:53 | read the prompt built in reply()
- "It also sends the caller's address, as the server sees it, in a request header." | src/casedesk/api.py:88 | read the reply route and gateway headers
- "Development also needs a fault the rules mark as a product defect, which is only the upgrade rollback." | src/casedesk/desk.py:83 | read RULES; test refuses C-1041
- "the app lists commands for a technician and has no code that runs them." | src/casedesk/diagnose.py:10 | searched src for subprocess and os.system, none found
- "the rules read the first 400 lines, and the first 400 characters of each." | src/casedesk/diagnose.py:94 | read the slicing
- "A paste over 20,000 characters is refused." | src/casedesk/api.py:29 | test posts 20001 characters and gets 422
- "nine invented cases in `src/casedesk/data.py`, written in a simplified log format." | src/casedesk/data.py:14 | counted CASES
- "both kinds need a diagnosis first." | src/casedesk/desk.py:80 | escalate on a fresh case answered 409

## Not run

- None of the Try it steps were skipped. They were done on the live page. The Run it commands were run in a copy of the folder, except that the server was checked with curl and then stopped.

## Pictures

- Pending. `docs/main.webp` and `docs/after.webp` are added later by a script.

## Unsure

- None.
