# Claims

- "Playback rules are plain functions." | web/src/player.ts:59 | read stepPlayer and chooseRung; npm test 17 passed
- "The choice of quality and the start of a stall take a state and a bandwidth and return a new state, so tests can run them without a screen." | web/src/player.ts:59 | web/test/player.test.ts passed
- "The limit: the connection is a fixed profile, not a real network." | web/src/player.ts:21 | read bandwidthAt
- "The checks on screen run the same rules." | web/src/acceptance.ts:11 | live: Run all checks, 8 of 8 passing
- "Four run the playback code in your browser and four run the chat code on the server with a made-up clock." | src/viewerlab/acceptance.py:10 | live run; read the Clock class
- "They do not click through the page." | web/src/acceptance.ts:11 | read both check files
- "A message refused by a chat rule gets a reason." | src/viewerlab/chat.py:38 | live: link, fast second message and repeat showed reasons
- "The rules refuse empty text, more than 200 characters after extra spaces are removed, links (www. or an http or https address), three listed phrases, a second message within 1.5 seconds and a repeat of your own last message within 10 seconds." | src/viewerlab/chat.py:6 | pytest 20 passed; live probes
- "A message over 2,000 characters gets a general \"unavailable\" notice instead." | src/viewerlab/api.py:23 | live: 2,100 characters showed "Chat is unavailable right now"
- "Chat picks up after going offline." | web/src/main.tsx:82 | live: offline then good
- "The limit: one request returns at most the newest 50, so a long break skips older ones, and a message posted just before your own can be missed." | src/viewerlab/chat.py:82 | read since()
- "Eight checks run and each shows what it measured." | web/src/main.tsx:200 | live run
- "The server keeps the last 500 messages and adds an invented one every 2 seconds." | src/viewerlab/chat.py:79 | read _add and advance

## Not run

- `uvicorn` on port 8080: run on another port.
- The Docker image build.

## Pictures

Pending; a script adds them.

## Unsure

None.
