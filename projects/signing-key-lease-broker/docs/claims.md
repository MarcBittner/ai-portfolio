# Claims checked

- "The model does not decide access." | src/keylease/broker.py:38 | read decide(): no model call; POST /api/x/lease locally gave decisions with no gateway set
- "The model's note is checked." | src/keylease/brief.py:20 | acceptable() run on drafts: a new digit rejected; "ninety leases" and "proves no attacker got in" passed; live draft rejected for not saying drill
- "A lease is capped and tied to one service." | src/keylease/broker.py:50 | asked 3600 s, got 300; sign as webhook-worker refused; left_s unchanged by a 2 s wait except for new log entries
- "It moves with log entries and test requests, not with the clock on the wall." | src/keylease/broker.py:73 | lease showed 299 s left after a 2 s sleep; advance_s 300 expired it
- "The drill tests its own work." | src/keylease/broker.py:143 | drills on each service: tx-sender-1 and tx-sender-2 five checks, webhook-worker and ci-runner four, rpc-edge two
- "Limit: some drills run fewer than five checks." | src/keylease/broker.py:148 | same run; a second drill on the other sender in one session gave four
- "A change to a logged field is caught." | src/keylease/broker.py:23 | Edit the log on the live page: verification failed at entry 2; pytest covers edit, rehash and cut tail
- "Five checks appear." | src/keylease/broker.py:189 | live page step 4 showed five passes

## Not run

- The git clone line: the repository was already present. run.sh setup, test, eval and lint were run on a copy with Python 3.13; serve was not left running.

## Pictures

- Pending. docs/main.webp and docs/after.webp come from a script.

## Unsure

- Nothing kept that is unsure.
