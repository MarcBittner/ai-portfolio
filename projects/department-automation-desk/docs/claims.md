# Claims

- "The order of the list is arithmetic." | src/opsdesk/core.py:31 | posted new requests with TestClient; rank() sorts on score() output, which reads form fields only
- "The model writes text and has no say in the order." | src/opsdesk/core.py:54 | brief() result is stored apart from the request row; rank() does not read it
- "The result is only as good as those numbers, and a new request is assumed to read free text and to have 60% of its work done by the tool." | src/opsdesk/api.py:98 | added the example request in the live app; detail showed 60% done by the tool
- "A ticked box keeps a decision with people." | src/opsdesk/core.py:19 | added a request with decides=true and 2000 runs of 600 minutes; verdict People decide
- "A request marked "Decides about a person" gets "People decide", however fast it would pay back." | src/opsdesk/core.py:19 | same run
- "A request about rejecting applicants with the box left empty is scored like any other." | src/opsdesk/core.py:19 | added "Reject applicants" with decides=false; verdict Build now
- "Rollout waits for a full check." | src/opsdesk/core.py:166 | ran all four tools with one item unreviewed: 409
- "The server refuses it until every item of the latest run is reviewed and at least 80% are approved." | src/opsdesk/api.py:142 | 5-item runs: 1 wrong gave 200, 2 wrong gave 409; 4-item runs: 1 wrong gave 409
- "A new run that finishes takes the rollout back." | src/opsdesk/api.py:123 | read the code; the run route discards the key from the rolled-out set
- "Known gap: a model reply with the wrong shape, such as a list where a team name belongs, can make a run or a new request fail." | src/opsdesk/core.py:109 | fake reply {"team":["IT"]} raised TypeError in route_ticket
- "Four requests have a working tool: invoice matching, policy answers, ticket routing and interview booking." | src/opsdesk/data.py:56 | ran all four through the API
- "Visitors can add 20 requests" | src/opsdesk/api.py:94 | added requests until 429

## Not run

- The `export LLM_GATEWAY_URL=` line was run empty locally. A real endpoint was not set up here; the live demo answered with AI labels.
- The port: the server was tried on a local port and answered /health.

## Pictures

pending

## Unsure

none
