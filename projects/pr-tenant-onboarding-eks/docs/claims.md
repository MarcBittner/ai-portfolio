# Claims

- "The model proposes values and code filters them." | src/prtenant/spec.py:72 | live Rushed request set memory_gib to 1, a digit found in the image name; owner=x@y.com was dropped locally
- "Code decides whether it can merge." | src/prtenant/api.py:85 | pytest: merge of the risky file returns 409
- "Isolation probes include controls." | src/prtenant/checks.py:67 | live run listed denied probes and three controls
- "Some wrong comments are replaced." | src/prtenant/review.py:24 | stubbed "It can merge." on a blocked file was replaced; "Nothing is blocked, merge it now." was kept
- "Suggested fixes restore safe values." | src/prtenant/checks.py:91 | repair of a tenant named bluefin-bank still failed the name check

## Not run

- Nothing. Try it steps were run on the live address, and the Run it commands in a copy of the folder.

## Pictures

- Pending. docs/main.webp and docs/after.webp are added later by a script.

## Unsure

- None.
