# Claims

- "The answer is Not promoted: 12.3% of online, updated Macs in the early ring have a fault." | src/ringboard/fleet.py:148 | promoted on the live page; POST promote: 409 with 12.3%
- "macOS now reads Will miss target, with a forecast of 93% against 95%." | src/ringboard/fleet.py:241 | did the steps on the live page: 93% and 95%
- "The forecast rises to 97% and macOS reads On track." | src/ringboard/fleet.py:212 | filed the exception on the live page: 97%
- "The rule is refused: it would lock out 161 devices, shown by region." | src/ringboard/security.py:51 | previewed on the live page: 161 devices, three regions
- "Data: 6,350 invented devices in three regions, built from a fixed random seed." | src/ringboard/fleet.py:68 | live page headline: 6,350 endpoints in 3 regions
- "It is rejected for new digits, or for a missing macOS, Windows, Ubuntu or iOS." | src/ringboard/update.py:29 | ran the tests and called problems() with a changed draft
- "Two platforms with swapped figures pass, and so does "thanks to"." | src/ringboard/update.py:32 | called problems() with swapped figures and "thanks to": no fault
- "On Windows and Linux, rolling back removes the update from the current ring." | src/ringboard/fleet.py:169 | stopped each platform in a probe and counted installs by ring
- "Installed and fault shares count only devices that are online." | src/ringboard/fleet.py:125 | read the gate code

## Not run

- None of the Try it steps were skipped. They were done on the live page. The Run it commands were run in a copy of the folder; the server was checked with curl and then stopped.

## Pictures

- Pending. `docs/main.webp` and `docs/after.webp` are added later by a script.

## Unsure

- None.
