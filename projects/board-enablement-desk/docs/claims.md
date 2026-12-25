# Claims checked for board-enablement-desk

- "Driver matching is a small C program." | native/hwmatch.c:17 | tests passed
- "The limit: the first matching line wins, and the two tables are invented samples." | native/hwmatch.c:43 | read
- "A partner driver under a licence off the allowed list is not turned into a package." | src/enable/core.py:71 | tests passed
- "If the newer kernel tables hold no driver either, the part blocks until it is left out." | src/enable/core.py:75 | live demo: camera blocked until deferred
- "The limit: the server accepts leaving out any part, not only that one." | src/enable/core.py:126 | assess() with every part deferred gave GO
- "The server keeps no state between requests." | src/enable/app.py:14 | read
- "An unknown board or release is refused." | src/enable/app.py:41 | read
- "a probe is at most 8000 characters and 40 devices." | src/enable/app.py:17 | read
- "The patch list names patches that have no content here, and it is shown before you apply a backport." | src/enable/core.py:146 | assess() with nothing applied listed the series
- "A missing firmware file holds a listed part back until you apply its fix." | src/enable/core.py:60 | live demo: Compute GPU needed firmware until Add firmware
- "The limit: an unlisted device ID that matches a driver pattern has no firmware check and no test, and can pass." | src/enable/core.py:112 | assess() on an NVMe ID off the board list gave GO

## Not run

- The Try it steps were run on the live demo. The Dockerfile was not built.

## Pictures

Pending: docs/main.webp and docs/after.webp are to be added by the picture script.

## Unsure

- Nothing kept.
