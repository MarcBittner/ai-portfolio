# Claims

- "The review verdict does not come from a model." | src/goldpath/review.py:56 | POST /api/review with and without a gateway runs review() first; read: the model reply only fills result comment
- "A model's tool call is compared with the built-in reading." | src/goldpath/agent.py:54 | stubbed model reply choosing delivery_scorecard for a delete request was rejected; a reply with another team, store and tier was accepted; "evil-corp" was accepted when the request named no service
- "Digits in a model's advice are checked." | src/goldpath/api.py:72 | pytest test_unsupported_number_is_replaced passed; read numbers_grounded, which only compares runs of digits
- "It runs without a model." | src/goldpath/agent.py:76 | ran the local page with no LLM_GATEWAY_URL: each request was planned by the rules
- "The page shows the chosen tool, who chose it, and eight files for a Go service with its Terraform and pipeline." | src/goldpath/scaffold.py:338 | pressed New export service and Run in the local page: 8 files
- "The verdict is block, with four findings and their line numbers." | src/goldpath/review.py:78 | Run review gate on the risky sample in the local page: four block findings
- "Press Call tools/list now to see the three tools an agent gets." | src/goldpath/mcp.py:13 | the local page listed the tools; counted TOOLS
- "Delivery figures over 8 weeks of generated history, and ranked investments" | src/goldpath/metrics.py:9 | opened tab 3 in the local page: "Last 8 weeks"
- "The limit: a split credential can pass, and an open network rule is only looked for in Terraform files." | src/goldpath/review.py:10 | the eval lists split-secret as a miss; review() passed a k8s.yaml line with 0.0.0.0/0
- "The limit: it misses phrasings such as is the platform actually making us faster?." | src/goldpath/samples.py:58 | python -m goldpath.evaluate lists that case as a miss

## Not run

- The live address: this session's network refuses the host. The Try it steps were done on a local run.
- A real model gateway: the checks were run with a stubbed reply.
- The generated service was not built, and its Terraform was not validated.

## Pictures

Pending; a script adds docs/main.webp and docs/after.webp.

## Unsure

Nothing.
