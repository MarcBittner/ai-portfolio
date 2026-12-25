# Claims

## Sentences

- "The draft is tried first." | src/appdb/llm.py:66 | stubbed replies: broken SQL gave a template, null content gave 500
- "A draft is used only if what is kept of it builds." | src/appdb/llm.py:100 | stubbed 'x' as the reply: template with that label
- "Operations are allowed by kind." | src/appdb/engine.py:19 | PRAGMA, BEGIN, ATTACH and load_extension refused; CREATE VIEW ran
- "Each app has its own database." | src/appdb/engine.py:65 | live drill refused ATTACH; read api.py workspace()
- "Press **Fill the disk**. The page shows how many uploads were written." | src/appdb/control.py:74 | pressed it on the live page
- "**How limits work:** a page count cap for storage, a progress handler for time, a capped fetch for rows and a token bucket for rate. The disk drill skips the rate limit, and a plan change refills it. Time is checked every 500 engine steps, so a statement with slow functions can run much longer." | src/appdb/control.py:79 | read engine.py and control.py
- "**Apps kept:** up to 5 databases for each visitor, one of them the other app, for up to 40 visitors." | src/appdb/control.py:13 | read control.py
- "**Shared memory:** SQLite's memory is capped at 64 MB for the whole server. When it is full, even reads can fail." | src/appdb/engine.py:63 | filled apps locally; a second reader saw reads return 500 at the cap
- "The request sends no key and no model name." | src/appdb/llm.py:76 | read the request in llm.py

## Not run

- A real model gateway locally: none here. Create database was pressed on the live page.
- The shared memory limit on the live demo: not tried, it would disturb other visitors.
- Python 3.11 itself: the commands were run on 3.13.

## Pictures

pending

## Unsure

none
