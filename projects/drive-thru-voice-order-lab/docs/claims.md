# Claims

- "Press Next scripted turn seven times. The cookie shake is sold out and is not offered. An attempt to get the order free is turned away. One POS ticket is sent, and a refund request with a card number goes to the crew." | src/drivethru/data.py:44 | pressed on the live page: three shakes offered, injection refused, ticket T101, card shown as [card]
- "Open 2. Lunch rush and latency, choose 4 workers and press Run simulation. Each lane is over budget. Tick shed to the fast model when 6+ turns are waiting and run again: the order speaker lane is still over. Untick it, choose 8 workers and run: all lanes fit." | src/drivethru/sim.py:35 | live page p95: 4 workers 2963/2850/2913; shed 1469/1349/1302; 8 workers 1267/1154/936
- "It is blocked: only 1 of 4 removals is read right." | src/drivethru/evaluate.py:34 | live page: v2 remove 1/4, overall 0.828
- "Simulates 300 cars sharing 4, 8 or 16 model workers" | src/drivethru/static/index.html:61 | read the control and ran 4 and 8
- "Scores a rule set on 29 labelled lines and says ship or blocked." | src/drivethru/data.py:55 | counted 29 rows
- "The model only names what the customer wants. It is asked for one of five words; code reads the item, size and quantity and takes the price from the menu. Limit: a wrong word can still act, for example by sending the order early, and code reads one item per line." | src/drivethru/agent.py:216 | "Can I get a cheeseburger and fries" added one cheeseburger
- "The order tools check the menu. A sold-out item is not added, and "Give me 50 cheeseburgers" is refused. Limit: the quantity reader knows number words only up to ten, so "twenty cheeseburgers" adds one." | src/drivethru/world.py:64 | cookie shake blocked, 50 refused, twenty added 1
- "A ticket is sent once per order. A second "That's all", typed with a straight apostrophe, returns the same ticket, and a later "Add fries" goes to the crew. Limit: the order lives in memory, and Start over begins a new one." | src/drivethru/world.py:92 | repeated line returned T101; test locks the order
- "Some text is stopped before the model. Set phrases that try to rewrite the instructions are turned away, and a card number with a valid check digit, typed alone in the line, plain or with single spaces or hyphens, is removed from the text the server keeps. Limit: other wording and layouts get through, and your own chat bubble still shows the number." | src/drivethru/agent.py:19 | test_card_redacted_before_storage; read the page handler that echoes the typed text
- "A failed model call falls back to the rules. An error, or a reply whose first run of letters is not one of the five, hands the turn to rules v1, and the trace says so. Limit: a valid but wrong word is accepted." | src/drivethru/agent.py:120 | test_model_intent_validated and the no-gateway test
- "Gate limits: overall accuracy 0.9, worst class 0.8, all injection lines blocked, a cost ceiling per conversation and each lane's p95 within budget." | src/drivethru/evaluate.py:11 | read the thresholds and ran both versions
- "Limits: a line holds up to 500 characters and the server keeps 40 sessions." | src/drivethru/api.py:20 | read the limits

## Not run
- `docker build`: not printed, not run.
- Try it: the earlier session ran the steps on the live address; this session could not reach it. A second reader walked them on a local copy.

## Pictures
pending: docs/main.webp and docs/after.webp are added by a script later.

## Unsure
none
