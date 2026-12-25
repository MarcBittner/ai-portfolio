# Claims

- "The halt is decided by code." | src/protex_fleet/rollout.py:62 | local app: v2.14 halted at ring 2, burn 6.27x
- "A function compares the ring's bad-event ratio with a 1% budget and decides whether to halt." | src/protex_fleet/rollout.py:67 | local app: ring 1 passed at 0.32x, ring 2 halted
- "The limit: it judges the ring as a whole, so a small group's fault can hide in a large healthy ring, and it does not read latency." | src/protex_fleet/rollout.py:67 | read of evaluate_gate(): halt uses the total burn only
- "It is built from the finished result and does not feed back into the gate." | src/protex_fleet/api.py:84 | local app: summary after the halt
- "With no gateway set, or no usable reply, a template writes the summary and the page says so." | src/protex_fleet/summary.py:62 | local app with no gateway: "Template text (no model configured)"
- "It names a clip whose bucket is outside the EU." | src/protex_fleet/residency.py:28 | local app: clip-EU-01-01 named
- "The limit: it reports a misplaced clip and does not block the move." | src/protex_fleet/residency.py:53 | local app: the move succeeded and the tile turned red
- "A tile per region, a table of 24 sites, and 7-day charts for one site" | src/protex_fleet/data.py:191 | local app
- "Rollout: rings of 2, 5 and 24 sites, each watched for 6 simulated hours." | src/protex_fleet/rollout.py:49 | local app timeline
- "the Terraform and workflow in `src/protex_fleet/files` are shown on the page and never applied." | src/protex_fleet/api.py:123 | read of the files route: text only

## Not run

- the model path: no gateway here
- no hosted demo: all steps run on the local app

## Pictures

- pending

## Unsure

- none
