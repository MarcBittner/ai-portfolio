# Claims

- "It is sent up to three findings in words, not the diff." | src/soilops/review.py:88 | read facts
- "A reply with digits absent from those findings, or over 600 characters, gives way to a template." | src/soilops/review.py:104 | read explain
- "The API checks values, and the database has its own `CHECK` constraints." | src/soilops/db.py:14 | live: pH 14 rejected "less than or equal to 11"
- "Six delivery gates, request counts, mean latency and recent requests" | pipeline.json:1 | live screen 2
- "SQL works out the mean and range of organic carbon." | src/soilops/db.py:70 | read summary query
- "so visitors see each other's activity" | src/soilops/api.py:98 | live screen 2 listed requests from other visits
- "Normal responses carry an `x-request-id` header." | src/soilops/api.py:96 | pytest test_metrics_count_requests_by_route_and_status
- "Three fields with generated samples from a fixed seed." | src/soilops/db.py:26 | read FIELDS and _seed
- "It can still explain them badly." | src/soilops/review.py:104 | read

## Not run

- none: the run commands were run in a copy with a local build of the page; steps 1 to 5 were walked on the live demo

## Pictures

pending
