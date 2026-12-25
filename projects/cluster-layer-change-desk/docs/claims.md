# Claims

- "The later layer wins, and the winner is recorded." | src/layerdesk/fleet.py:59 | test_fleet_size_and_layer_precedence passed; nodes.min on aws-use1-prod-c comes from cluster:aws-use1-prod-c; src/layerdesk/app.py advance does not change the base layers
- "Losing a scrape job blocks the stack." | src/layerdesk/plan.py:71 | preset "Trim scrape jobs" in a local browser blocked 23 stacks; POST /api/runs with alerts.drop_rate 100000 blocked 0
- "A block comes from what the change alters." | src/layerdesk/plan.py:67 | preset "Bigger prod nodes" blocked 0 stacks although aws-apse1-prod-a has a blind alert
- "The server holds the wave order." | src/layerdesk/app.py:101 | POST /api/runs global network.policy audit: staging applied, then advance with approve=true answered "prod has 16 blocked stack(s)"; prod without approve is refused (tests/test_desk.py:59)
- "Changed environments go dev, staging, prod, and a direct call to apply a blocked wave is refused." | src/layerdesk/app.py:101 | tests test_waves_go_dev_staging_prod_and_prod_needs_approval and test_blocked_wave_cannot_be_applied passed
- "Four ready changes, or pick a layer, a key and a new value" | src/layerdesk/app.py:19 | the four preset buttons are built from PRESETS
- "Block rules: a removed scrape job, a node minimum above the maximum, a version downgrade or a skipped minor version, a prod network policy other than default-deny, and a prod minimum under three nodes." | src/layerdesk/plan.py:67 | read findings(); POST /api/runs environment:prod nodes.min 2 blocked 15 stacks
- "the newest 200 plans are held in memory, so a restart drops them." | src/layerdesk/app.py:16 | read the eviction loop; not filled up
- "The counts show 14 of 24 stacks touched, 14 node pools replaced and 2 that keep an override." | tests/test_desk.py:35 | local browser walk and the test
- "23 stacks are blocked because an alert would go blind, and the apply button for dev is disabled." | tests/test_desk.py:41 | local browser walk

## Not run

- The live address answered 404 on /, /health and /api/fleet, so the Try it steps were run in a browser against a local server.
- `docker build` and `docker run`: not run here.
- `terraform validate` and `terraform plan`: not run, so the README makes no claim about them.
- Run it was run in a copy of the folder with Python 3.13 (12 tests passed), not 3.11.

## Pictures

Pending.

## Unsure

Nothing.
