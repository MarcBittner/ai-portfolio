# Claims

- "A red check blocks its own pillar." | src/pillarboard/services.py:44 | live gate: comms, compliance, payments blocked; matching, scheduling can release
- "A full column refuses a card from another column." | src/pillarboard/services.py:82 | live: Move to review was refused at limit 3
- "The bottleneck is counted, not guessed." | src/pillarboard/services.py:63 | live: review, 15 item-days
- "Payments: the app records an authorization of $149.00." | src/pillarboard/services.py:5 | PRICE_CENTS = 14900; message text read
- "the app records an authorization of $149.00." | src/pillarboard/services.py:5 | PRICE_CENTS = 14900
- "Six checks for each of five pillars" | src/pillarboard/services.py:36 | live gate read

## Not run

- Waitlisting by filling an hour was not pressed live; pytest (8 passed) and code read. The server start lines were run locally on another port.

## Pictures

- pending

## Unsure

- none
