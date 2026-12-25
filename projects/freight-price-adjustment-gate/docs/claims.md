# Claims

- "Limits are checked before a change runs." | src/freightgate/api.py:63 | fresh server: three changes showed blocked; test_blocked_adjustment_never_runs got 422
- "A floor lifts low prices." | src/freightgate/pipeline.py:104 | runs reported dozens of quotes lifted to the floor
- "Part of the traffic is held back from the change." | src/freightgate/experiment.py:11 | Chicago run 1: 54 control, 47 treatment
- "Approval needs a measured gain." | src/freightgate/api.py:82 | Minneapolis approve gave 409 "measured verdict is inconclusive"
- "The experiments and decision log are shared by all visitors and cleared on restart." | src/freightgate/api.py:21 | read: module level dictionaries
- "Approving changes no price, and the same change can be approved again." | src/freightgate/api.py:85 | posted approve twice for Los Angeles: both recorded
- "Seven price changes, each with its check results" | src/freightgate/adjustments.py:3 | /api/adjustments returned seven entries

## Not run

- Live address: refused by this session's network. Steps 1 to 4 were run in a local browser on a fresh server.

## Pictures

Pending.

## Unsure

None.
