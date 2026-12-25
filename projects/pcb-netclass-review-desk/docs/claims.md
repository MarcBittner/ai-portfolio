# Claims

- "Violations and fixes come from code, not the model." | src/pcbreview/rules.py:59 | read rules.py and fixes.py: neither imports the model code; local run with no model listed the violations and fixes
- "Geometry checks measure a simplified board: spacing is checked between traces, while vias are only counted." | src/pcbreview/rules.py:71 | read the loops: clearance pairs traces only, vias are compared by count
- "An offered fix has been re-checked." | src/pcbreview/fixes.py:83 | pytest; POST /api/review with a fix step on width:3V3_RAIL gave 409
- "The violation must be gone, with no new one." | src/pcbreview/fixes.py:92 | walk of the page: 3V3_RAIL widening refused for two new spacing violations
- "A violation already listed can still get worse, because the comparison uses rule and net names, not distances." | src/pcbreview/fixes.py:91 | two-trace board: widening P was offered and clearance:P+S went from 0.225 to 0.0
- "A name rule can overrule a suggested class." | src/pcbreview/assist.py:34 | stand-in model answering "signal" for VIN_48V gave high_voltage, "Overruled"
- "If the name rules read a net as high voltage and the model names a different class, high voltage is suggested." | src/pcbreview/assist.py:34 | same run; an answer naming two classes also gave high_voltage
- "After a check for USB names, the rules look for 24V, 36V, 48V or 60V, or HV as its own underscore-separated word." | src/pcbreview/assist.py:11 | read the patterns; second reader: USB_48V gave usb_diff, HVBUS was not high voltage
- "Explanations get a narrow number check." | src/pcbreview/assist.py:52 | stand-in model: "7 mm" fell back to checker; "7mm" and "seven" were shown as model text
- "Some standalone numbers in the model's answer are compared with the checker's violation and fix sentences, and a mismatch brings back those sentences." | src/pcbreview/assist.py:39 | stand-in model: "It needs 7 mm." gave source checker
- "Numbers joined to letters, written in words or used wrongly can get through." | src/pcbreview/assist.py:39 | stand-in model: "7mm", "seven" and swapped values returned source model
- "The page asks before it changes the board." | src/pcbreview/static/index.html:127 | walk of the page: the list changed after Approve fix and Approve class
- "The API replays whatever steps a caller sends: it rejects an unverified fix, but accepts a class step that lowers a net's class." | src/pcbreview/api.py:45 | fix step on width:3V3_RAIL gave 409; assign VIN_48V to signal was accepted
- "With no model configured, name rules suggest the class, the checker's sentences explain the violation, and the page says so." | src/pcbreview/llm.py:13 | local server with LLM_GATEWAY_URL empty, both buttons pressed
- "25 planted faults per rule on simple parallel routes, with a fixed seed." | src/pcbreview/evalrun.py:54 | python -m pcbreview.evalrun
- "Passing does not show how it would do on a production board." | src/pcbreview/evalrun.py:23 | read clean_board: straight parallel routes only

## Not run

- Try it steps 1 to 5 were run with Chromium on the live address and on a local server.
- Run it: install, pytest, evalrun and uvicorn were run on Python 3.13 in a copy of the folder, with the venv outside it and uvicorn on port 8107. Python 3.11 was not tried.
- LLM_GATEWAY_URL pointing at a real endpoint was not run here; the live demo answered with a model.

## Pictures

Pending (docs/main.webp, docs/after.webp).

## Unsure

None.
