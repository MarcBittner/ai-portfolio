# Claims, for the reviewer

- "**Code decides, the model only words the summary.**" | src/fleetdesk/api.py:100 | read analyze(): detail() runs before narrate(); test_llm_engine_accepts_valid_and_rejects_invalid passes
- "**A made-up reference gets the answer rejected.**" | src/fleetdesk/llm.py:24 | verify() with [a1] [a99] returned invalid; with no ids returned invalid; with [a1] [a99, a100] returned valid, so the limit is stated
- "**Nothing is executed.**" | src/fleetdesk/actions.py:54 | dry_run() only returns a status; live "kubectl delete namespace milvus" answered blocked
- "A command must match a short allow-list." | src/fleetdesk/actions.py:20 | ran check() on delete, drain, `;`, --replicas=0, terraform destroy (all blocked) and terraform apply -destroy (passed with a second name)
- "Its 25 alerts become 2 incidents and 2 suppressed warnings. Grouping by cluster alone would have opened 8." | tests/test_api.py:22 | live page, first storm
- "Four guided storms as buttons, and a list of all eight" | src/fleetdesk/scenarios.py:301 | live page
- "Burn rates over four windows and the paging rule's verdict" | src/fleetdesk/analyze.py:139 | live page shows 5m, 30m, 1h, 6h

## Not run
- Nothing under Try it was skipped. The live model answered with the small fallback tier.
- The Docker image was not built.

## Pictures
- pending

## Unsure
- none
