# Claims for review

## Bold claims

- "One failed check does not stop the others." | src/accesstrace/policy.py:45 | noor.haddad in the app showed two failed checks at once; the loop runs each entry of CHECKS the tier calls for
- "The worst result wins." | src/accesstrace/policy.py:53 | fixed only the group check for noor.haddad: STEP UP; tests also fix only the factor check: DENY
- "Block mode is refused while known work would stop." | src/accesstrace/appcontrol.py:34 | pressed Switch ring to Block on the field ring: refused with both names
- "A detection can open its sign-in." | src/accesstrace/detections.py:73 | opened the sign-in trace from the sam.webb card; the dana.cole card has no button

## Numbers

- "There are nine checks on identity, device and endpoint." | src/accesstrace/policy.py:14 | counted the entries of CHECKS
- "Three rules look for a success after repeated denied pushes, a sign-in from a host with a fresh high detection, and one from a host whose sensor reported degraded in the hour before." | src/accesstrace/detections.py:30 | counted RULES; the app showed three detections
- "Data: six sign-ins, six devices and four apps, written by hand in data.py." | src/accesstrace/data.py:42 | counted SIGNINS, DEVICES and APPS

## Not run

- Try it steps 1 to 5 on the live address: the session's network refuses the host. They were run in Chromium against a local server, and all matched.
- Python 3.11 itself: tests and server ran on Python 3.13.

## Pictures

- pending

## Unsure

- None.
