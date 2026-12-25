# Claims and where they come from

- "Code decides status, paging and the allowed fixes." | src/pipeconsole/engine.py:81 | read assess(); pytest 12 passed
- "The model is not asked for them." | src/pipeconsole/engine.py:146 | read explain(): the model returns a note and picks among allowed fixes
- "Limit: the thresholds are fixed numbers, such as a cost of 1.4 times the usual." | src/pipeconsole/engine.py:11 | read COST_SPIKE
- "A model draft is checked before it is shown." | src/pipeconsole/engine.py:127 | tests of refused drafts passed
- "It is refused if no JSON object with a note can be read from it, it picks a fix the checks do not allow, or its note has digits that are not in the facts." | src/pipeconsole/engine.py:133 | stubbed replies with a wrong fix and a new number were refused
- "Limit: commas are dropped before digits are compared, numbers written as words pass, the meaning is not checked, and a reply with no text in it can end in a server error." | src/pipeconsole/engine.py:128 | a reply saying "three hundred" passed; a reply content of None raised TypeError
- "Without a model the note comes from code, and the page says so." | src/pipeconsole/engine.py:153 | pressed Ask the model with no address set: "Written by code: the model did not answer."
- "This covers no address set, an unreachable server and an offline answer." | src/pipeconsole/llm.py:48 | read chat()
- "A decision is only recorded." | src/pipeconsole/api.py:74 | approved in Chromium: "simulated, nothing real changed"
- "The server refuses a fix that the checks do not allow for that pipeline." | src/pipeconsole/api.py:69 | tests/test_core.py got 409
- "Limit: there is no sign in, and the log is shared, short and lost on restart." | src/pipeconsole/api.py:18 | one deque of 50
- "A missing field, a wrong type or a value outside the agreed list is a break." | src/pipeconsole/engine.py:28 | read check_contract(); tests passed
- "A new field is allowed." | src/pipeconsole/engine.py:40 | the sample's extra field listed as allowed
- "Limit: it has no range checks, so a negative amount passes." | src/pipeconsole/engine.py:33 | posted amount_cents -5: no break
- "This console checks five pipelines, proposes a fix where one is needed, and lets a person approve it." | src/pipeconsole/domain.py:36 | five rows in Chromium
- "Paging: a contract break in a money pipeline's sample events reads page on-call." | src/pipeconsole/engine.py:95 | Membership events read page on-call
- "Nothing is sent to anyone." | src/pipeconsole/engine.py:95 | read: page is only a field in the answer
- "Compaction is proposed when there is a spike and more than 10,000 small files." | src/pipeconsole/engine.py:92 | earnings rollup with 48,000 got compact_files
- "Decision log: the last 50 decisions, in memory." | src/pipeconsole/api.py:18 | after 55 decisions the log held 50
- "More partitions are proposed when a pipeline is past its delay target and the consumers needed, with a quarter of spare room, outnumber the partitions." | src/pipeconsole/engine.py:62 | live video got add_partitions

- "Limit: the note is a fixed template chosen by the main status, and a bare host name as the address ends in a server error." | src/pipeconsole/llm.py:25 | read: the request is built outside the try; a second reader got a 500 with example.com

## Not run

- The Try it steps on the live address: this session's network refuses that host. All five were run in Chromium against a local server with no model set.
- A real model: none is reachable here. Model replies were stubbed.

## Pictures

- Pending. docs/main.webp and docs/after.webp are added later.

## Unsure

- None.
