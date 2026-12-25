# Claims

- "A connection needs a signed token." | src/hpgr/api.py:106 | verify() before join; junk token closed 4401
- "On connecting, an expired token or one for another session is closed with code 4401." | src/hpgr/auth.py:43 | test_token_roundtrip_and_failures passed; a list-body token closed 4401
- "The token names the session, role and device and lasts 15 minutes." | src/hpgr/auth.py:28 | ttl 900
- "The role decides the message type." | src/hpgr/policy.py:4 | live headset guidance refused and counted in replay
- "The log shows edits." | src/hpgr/audit.py:11 | live: Tamper with event 3 then Verify: broken at 3; test deletes a middle row. Tail delete tried: still ok
- "It rebuilds the last step, the guidance and reading counts and the refusals from the stored events." | src/hpgr/api.py:93 | live replay: 12 events, step 6, 1 guidance, 3 telemetry, 1 refused
- "Six steps go by, one reading shows an alert for an angle of 72, and the headset's attempt to send guidance is refused." | src/hpgr/policy.py:11 | live guided scenario
- "A process accepts 200 sessions and does not free them." | src/hpgr/api.py:17 | code read: no removal from SESSIONS

## Not run
- Nothing: the Run it block was run in a clean copy on Python 3.11 with the port changed; the page answered 200.

## Pictures
pending

## Unsure
none
