# Claims

- "Fulfillment South goes **OFFLINE** although it has two circuits: both come from that carrier." | src/netdesk/wan.py:38 | live app, Cut carrier Metrocable: all South services down
- "The diagram and the tables come from one model." | src/netdesk/wan.py:92 | read only, api/network returns the circuits and services the page draws
- "Traffic is shed in business order." | src/netdesk/wan.py:93 | live app, Cut East fiber: warehouse slow, video and guest down
- "Weak points are found by failing each thing in turn." | src/netdesk/wan.py:153 | live app, list under Single points of failure
- "The firewall check reads rules in order, as a firewall does." | src/netdesk/firewall.py:59 | live app, Test: allowed by temp-printer-fix, then blocked with the proposed change
- "An unknown failure, zone or port returns 422." | src/netdesk/api.py:23 | pytest -q, 8 passed
- "The server stores nothing." | src/netdesk/api.py:44 | read only

## Not run

`pip install` in a new environment was not run. The live walk relayed the browser's requests through curl, because Chromium on this machine timed out loading that address.

## Pictures

Pending.

## Unsure

None.
