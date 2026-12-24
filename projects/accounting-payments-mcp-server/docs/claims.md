# Claims

- "The role decides the tools." | src/paymcp/gate.py:55 | live page button 4: refund denied to collections
- "The server checks the role on each tool call, not a prompt." | src/paymcp/gate.py:55 | code read; pytest
- "Charges and refunds wait for approval." | src/paymcp/gate.py:67 | live page buttons 2 and 5
- "No agent tool approves them." | src/paymcp/tools.py:1 | code read of TOOLS
- "While a charge waits, the same call returns it." | src/paymcp/gate.py:82 | code read of _pending; pytest
- "Card numbers are filtered first." | src/paymcp/gate.py:42 | live page button 3
- "In the text of a tool call, a run of 13 to 19 digits that passes the card check digit is removed, split by single spaces, dots or hyphens or not at all." | src/paymcp/pci.py:5 | redact() run on several spacings
- "A card next to other digits, or spaced another way in free text, can pass." | src/paymcp/pci.py:5 | redact() with slashes and double spaces returned False
- "Refused tool calls are logged too." | src/paymcp/gate.py:47 | live page audit log
- "MCP tool calls with their answers, and the last 100 logged entries" | src/paymcp/gate.py:38 | code read
- "Three roles, their tools, four scripted runs and a single-call box" | src/paymcp/gate.py:13 | live page
- "Tools: seven, with JSON schemas that reject unknown fields." | src/paymcp/tools.py:101 | code read
- "There are also three documentation resources and one prompt." | src/paymcp/store.py:30 | code read
- "A $25.00 refund waits for approval." | src/paymcp/static/index.html:1 | live page step 5 showed "Refund $25.00 of PAY-900"

## Not run

- none of the Try it steps were skipped; all were run on the live address.

## Pictures

- pending

## Unsure

- none
