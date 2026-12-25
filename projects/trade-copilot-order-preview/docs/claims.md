# Claims

- "A model order is checked against your words." | src/orderpreview/intent.py:82 | tests and eval bad model cases are rejected
- "Sending takes a separate confirm request." | src/orderpreview/api.py:98 | read intent.py and llm.py: no tool is offered to the model
- "A repeat of the same preview does not make a second order." | src/orderpreview/desk.py:110 | pressed Send it 5 times at once on the live address: one order
- "A stale preview cannot send a new order." | src/orderpreview/desk.py:115 | moved prices on the live address and confirmed: refused
- "The log can be checked." | src/orderpreview/audit.py:23 | edited a copy on the live address: replay failed
- "Runs 21 labelled cases, with one safeguard switched off if you choose" | src/orderpreview/evals.py:91 | python -m orderpreview.evals: 21 of 21
- "Risk checks: halted stock, order value over $40,000, a limit price more than 5% through the market (rounded down), buying power on a buy and short selling on a sell." | src/orderpreview/preview.py:7 | buy 100 NOVA at 51 refused on the live address; eval cases for each rule

## Not run

- Cancel and Break the primary quote feed on the live address; both are covered by tests
- the Try it steps were run on the live address with a headless browser

## Pictures

- pending

## Unsure

- none
