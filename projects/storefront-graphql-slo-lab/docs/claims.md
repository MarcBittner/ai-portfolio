# Claims

- "List items come from the catalog." | src/storefront_gql/builder.py:35 | build() with a stubbed reply naming an unknown code and quantity 999
- "A model item with an unknown product code is dropped and a numeric quantity is held between 1 and 50." | src/storefront_gql/builder.py:35 | same
- "Rules back up the model." | src/storefront_gql/builder.py:70 | build() with "not json" and a raising caller
- "Changes are refused when their check is down." | src/storefront_gql/gql.py:83 | each service set down, then the mutations
- "Failure is bounded." | src/storefront_gql/upstream.py:36 | read; ran the experiments
- "A service call that takes over 400 ms counts as a timeout." | src/storefront_gql/upstream.py:11 | read
- "After 5 failures in a row the breaker skips the next 8 calls." | src/storefront_gql/upstream.py:12 | read
- "Critical services: orders, catalog and lists fail a request that needs them." | src/storefront_gql/upstream.py:104 | each service set down
- "Objective: 99% of requests succeed within 500 ms." | src/storefront_gql/slo.py:9 | read
- "A page fires at a burn rate of 14.4 over the last 20 requests, a ticket when the rate passes 3 over a window of at least 50." | src/storefront_gql/slo.py:12 | read
- "Privacy: without LLM_GATEWAY_URL set, a built-in public gateway address is used." | src/storefront_gql/builder.py:15 | read

## Not run
none: the Try it steps were walked on the live address and on a local server.

## Pictures
pending

## Unsure
none
