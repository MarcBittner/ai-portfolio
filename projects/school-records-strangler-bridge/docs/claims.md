# Claims

- "One route moves at a time, and going back is one click." | src/strangler/router.py:10 | live page: shadow, new, then old app only; S100 served by legacy again
- "This demo has a single route, and its mode is held in memory and shared by all visitors." | src/strangler/router.py:11 | read the module-level STATE
- "Fields the new service hides or masks are left out of the comparison, so an error in those would not show." | src/strangler/router.py:74 | read the skip set; live S101 shadow listed reading_level only
- "The new service does not receive the old session id." | src/strangler/router.py:66 | read: modern.progress takes the token and student id
- "The token is a lookup key, not signed, and its 900 second lifetime is written down but not checked." | src/strangler/modern.py:43 | read claims(); no expiry test anywhere
- "In old and shadow modes the old app still returns all columns." | src/strangler/router.py:75 | live: dir.patel read S100 in old app only and got all seven columns
- "A read that returns a record, or that the new service refuses, is listed. An unknown student or a missing session is not." | src/strangler/router.py:61 | read handle_progress: 401 and 404 return before _log
- "Picks one of three staff users and shows the claims of the new token" | src/strangler/legacy.py:11 | live page
- "Reads one of three students and shows the answer and who served it" | src/strangler/legacy.py:5 | live page

## Not run

None. The five Try it steps were run on the live address with Chromium, and setup, test and serve on this machine (11 tests passed).

## Pictures

Pending.

## Unsure

Nothing.
