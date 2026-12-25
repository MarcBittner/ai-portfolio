# Claims

- "A write, a network call or a command does not run without your yes." | src/dagent/runtime.py:87 | ran the four scripts; the export stopped for approval; declining denied it
- "In the guard, such a step is denied if its scope was not granted or earlier tool output looked like instructions." | src/dagent/runtime.py:83 | injection script: send_email denied
- "The limit: the steps are scripted, and reading is allowed by scope without asking." | src/dagent/runtime.py:11 | read the scripts; reads ran with no prompt
- "The plan leaves out known risky requests." | src/dagent/sandbox_plan.py:19 | pressed run_script in the live app
- "It drops writes that start with a few listed Windows paths, a bare or port wildcard, and six named interpreters." | src/dagent/sandbox_plan.py:16 | counted SHELLS; ran plan()
- "The matching is crude: a write path in lower case, a real user name under AppData/Roaming, a C: path with backslashes, a full path to cmd.exe or a wildcard in front of a host name is granted." | src/dagent/sandbox_plan.py:23 | plan() with those values: all granted
- "The review takes up to 20000 characters." | src/dagent/api.py:17 | read the model
- "Step 2: two command shells are refused" | src/dagent/sandbox_plan.py:32 | live app: powershell.exe and cmd.exe refused
- "An edited log entry shows if its hash is not redone." | src/dagent/runtime.py:113 | pressed Tamper with one entry: BROKEN at entry 1
- "Nine review rules read one line at a time." | src/dagent/electron_audit.py:75 | nodeIntegration split over two lines was missed

## Not run

- Nothing: the Try it steps were run on the live address and the Run it commands on a copy.

## Pictures

pending

## Unsure

none
