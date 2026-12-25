# Claims

- "Each required field must point at a raw field that exists, no raw field may be used twice, the timestamp must be a number and the source address must be an IP address." | src/pilotdesk/normalize.py:44 | live app, Try a wrong mapping on the identity source: refused, "src_ip: raw value is not an IP address"
- "A refused mapping is replaced by a synonym table." | src/pilotdesk/normalize.py:86 | pytest -q, 24 passed, includes stubbed gateway replies
- "It must use the allowed fields and operators, name the report's ATT&CK technique, find at least one planted attack and raise at most 25 alerts." | src/pilotdesk/engine.py:145 | pytest -q, 24 passed
- "Recall must be at least 0.8, precision at least 0.7 and alerts at most 10 on the second day." | src/pilotdesk/engine.py:31 | live app, preview before tuning: refused with precision 0.5
- "It does not build lists of users or addresses to ignore." | src/pilotdesk/rules.py:172 | pytest -q, test_tuning_does_not_allowlist_users_or_addresses
- "Sessions: kept in memory, at most 200." | src/pilotdesk/engine.py:44 | read only
- "It is refused: on the new day, precision is 0.5 against a target of 0.7." | src/pilotdesk/engine.py:207 | live app, Try it steps

## Not run

Nothing left out. Try it steps run on the live address; tests and the evaluation run locally. The gateway path was not run against a real model locally.

## Pictures

Pending.

## Unsure

None.
