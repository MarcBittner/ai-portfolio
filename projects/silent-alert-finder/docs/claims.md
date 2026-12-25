# Claims

- "The top of the page shows 83 alerts that cannot fire, on 28 clusters." | src/silentalerts/app.py:90 | live app, first view
- "Scrape job, relabel filter, sample limit, then Mimir tenant; the first failed hop is named." | src/silentalerts/engine.py:57 | live app, trace on aws-use1-prod-1 Cilium stopped at the relabel filter
- "Press its button five times: dev, staging, then prod in three regions. The count at the top drops to 65." | src/silentalerts/fixes.py:75 | live app, pressed the five buttons, count 65
- "Guards are built from the list of clusters." | src/silentalerts/render.py:60 | live app, Show Terraform for alert rules
- "The 36 clusters and their settings are invented." | src/silentalerts/fleet.py:9 | live app, 288 pairs over 8 alerts
- "A scrape over the limit fails as a whole, so every alert on that job goes blind on that cluster." | src/silentalerts/engine.py:90 | pytest -q, 10 passed
- "A proposed pattern is at most 80 characters, and some patterns that could run slowly are refused." | src/silentalerts/app.py:24 | read only

## Not run

The Try it steps ran on the live address and the tests locally. `terraform validate` was not run.

## Pictures

Pending.

## Unsure

None.
