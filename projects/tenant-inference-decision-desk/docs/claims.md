# Claims

- "Code computes routing, cost and recommendations." | src/tidd/planner.py:72 | ran plan and all four reviews with no gateway
- "The model is asked only to draft a paragraph." | src/tidd/council.py:71 | read the only two gateway callers
- "The limit: the figures behind them are invented, so it is a sizing exercise." | src/tidd/planner.py:15 | read the options table comment
- "A traffic limit caps one customer's admitted requests." | src/tidd/planner.py:85 | 8x jump admitted 60 of 248 per second
- "Requests over it are told to retry." | src/tidd/static/index.html:66 | the page showed 188/s told to retry; no real requests exist
- "The limit: a jump can still add shared servers, and then other customers' bills rise too." | src/tidd/planner.py:115 | bank went from $805 to $1,004
- "A failed required standard blocks approval." | src/tidd/council.py:61 | pressed Approve on the CPU proposal: refused
- "The server accepts only a rejection then." | src/tidd/council.py:61 | pytest blocked proposal test
- "The limit: the person deciding types a name or role, and it is not verified." | src/tidd/council.py:59 | recorded a decision as "lead"
- "Model text with unknown digits is rejected." | src/tidd/council.py:87 | eval case with an invented saving was rejected
- "Each number written in digits has to match digits somewhere in the facts given." | src/tidd/council.py:87 | same case
- "The limit: units are ignored, and figures spelled in words are not checked." | src/tidd/council.py:87 | check_narrative returned True
- "A false "approved" is partly caught." | src/tidd/council.py:90 | eval case rejected
- "A few phrasings are rejected when the recommendation is rejection." | src/tidd/council.py:90 | called check_narrative
- "The limit: "You should approve this change" passes." | src/tidd/council.py:90 | check_narrative returned True
- "Planner: for the plan shown, it picks the cheapest model per step that meets the accuracy floor and region, and the speed target for steps other than the case summary." | src/tidd/planner.py:38 | read eligible() and route()
- "Capacity: server pools are sized for at most 65% of capacity at peak, with at least two copies." | src/tidd/planner.py:100 | pools showed two or more replicas
- "Decisions: a choice that differs from the recommendation needs a reason of ten characters or more." | src/tidd/council.py:64 | read record()

## Not run

- Live address: refused by this session's network, so the Try it steps were run on a local server of the same code.
- A real model gateway: not available, so no draft paragraph was produced.

## Pictures

Pending. A script adds them.

## Unsure

Nothing.
