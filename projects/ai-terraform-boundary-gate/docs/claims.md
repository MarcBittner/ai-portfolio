# Claims checked

- "Two checks, and either one blocks." | src/tfbound/rules.py:113 | local TestClient: open SSH plan gave blocked with the call allowed and finding NET-OPEN; a lambda plan gave blocked with a denied call and no finding
- "The built-in SSH request uses an allowed call and is still blocked." | src/tfbound/rules.py:51 | POST /api/review with the open_ssh plan: ec2:AuthorizeSecurityGroupIngress allowed, verdict blocked
- "The model does not give the verdict." | src/tfbound/rules.py:99 | read review(): no model call; model.pick returns only an id from a fixed list (src/tfbound/model.py:23); pytest keyword fallback test passed
- "A blocked plan is not approved." | src/tfbound/api.py:81 | POST /api/approve with open_ssh and name "Sam": refused as blocked
- "It also refuses names containing claude or assistant, or the separate word ai or bot." | src/tfbound/api.py:87 | "claude", "Claude 3", "the bot" refused; "chatbot" and "C l a u d e" approved
- "Some bad explanations are thrown away." | src/tfbound/model.py:48 | stubbed model: "This is safe to apply." and an unknown aws_ address rejected; "This looks harmless." kept
- "The log notices an edited entry." | src/tfbound/audit.py:33 | edited LOG[0]["who"] locally: /api/audit returned intact false
- "A create, update or delete of an unlisted resource type is denied." | src/tfbound/boundary.py:63 | aws_lambda_function create gave unknown:aws_lambda_function denied; a no-op entry is not checked
- "A log retention of 0, which means kept forever, is not flagged." | src/tfbound/rules.py:10 | retention_in_days 0 gave no finding

## Also seen

- A bucket policy with Principal {"AWS": ["*"]} passed. A policy with "Statement": 5 returned HTTP 500.

## Not run

- The git clone line: the repository was already present. The other commands were run on a copy of the folder with Python 3.13.
- A model in the local run: none was configured. The model steps were run on the live address.

## Pictures

- Pending. docs/main.webp and docs/after.webp come from a script.

## Unsure

- Nothing kept that is unsure.
