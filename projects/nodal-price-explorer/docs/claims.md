# Claims

- "A price has to add up." | src/nodal/schemas.py:23 | pytest test_a_price_that_does_not_add_up_cannot_be_returned passed; live publish rejected a row that did not add up
- "A price is rejected when it differs from energy plus congestion plus loss by about two cents or more." | src/nodal/schemas.py:23 | read the rule (over 0.02 in floating point); 50.02 against 50 is rejected
- "The same rule checks incoming readings, the latest prices and chart points." | src/nodal/schemas.py:31 | read: Reading, NodePrice and Point inherit PriceParts; Break does not
- "A bad reading does not leave a hole." | src/nodal/api.py:45 | live publish: CST_GEN_01 kept a price and was marked stale
- "A node with no accepted reading for six hours drops out of the latest prices." | src/nodal/api.py:45 | read the query (6 hour window); not reached with the built-in feed
- "The database does the averaging." | src/nodal/api.py:74 | local run: 72 hours returned 73 points from 286 rows
- "Ranges longer than a day are averaged by hour in PostgreSQL, so the browser gets fewer points." | src/nodal/api.py:69 | live 7 days: 169 points from 672 rows
- "Prices load before the chart code." | web/src/App.tsx:6 | read the lazy import; npm run build split the chart into its own file
- "The market time reads Jul 14, 17:30 and the Coast dots on the price map are red." | src/nodal/sim.py:8 | live app after reset
- "The chart switches to CST_LOAD_09, and the line above it splits $191.87 into energy, congestion and loss." | src/nodal/sim.py:39 | live app after reset
- "A message says that 47 readings were stored and 1 rejected, and names the node and the reason." | src/nodal/api.py:125 | live app publish
- "48 nodes coloured by price, congestion or gap to day-ahead" | src/nodal/sim.py:1 | local run returned 48 nodes
- "Real-time, day-ahead and congestion for one node, with buttons for 24 hours, 3 days or 7 days" | src/nodal/api.py:58 | live app
- "After a reset the 7 days view fails for five of the nodes, because rounding the hourly averages breaks the price check." | src/nodal/api.py:85 | 7 day requests after a reset returned 500 for five nodes, also on the live address
- "The six nodes whose real-time price moved furthest from day-ahead in 24 hours" | src/nodal/api.py:105 | live app listed six
- "Prices must be between -500 and 5000." | src/nodal/schemas.py:18 | read the field limits
- "After 95 publishes the app asks you to reset." | src/nodal/api.py:117 | local run: 95 publishes returned 200, the next 409
- "All nodes" | web/src/App.tsx:134 | the table heading in the live app

## Not run
- `pip install -e '.[dev]'` was run as `uv pip install` into a fresh environment. The database was a packaged PostgreSQL 16 on a local socket.
- The Docker image was not built.

## Pictures
pending

## Unsure
none
