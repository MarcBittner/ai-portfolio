# Claims checked for the README

- "The simulator grades the model's plan." | src/phonefleet/api.py:84 | fake gateway reply run through /api/propose; live walk with the shared model showed "Model's plan, graded by the simulator"
- "A host count outside 1 to 60 is refused." | src/phonefleet/sim.py:56 | test_model_plan_out_of_bounds_is_rejected and test_validate_bounds pass
- "A model memo line needs a finding tag." | src/phonefleet/capacity.py:151 | planted line without a tag was rejected by python -m phonefleet.evaluate
- "A missing setting takes the default." | src/phonefleet/sim.py:54 | fake reply {} came back with source "model"
- "At normal and double load the simulator needs the same number or one more." | src/phonefleet/capacity.py:58 | eval printed 5/6, 6/6, 13/13, 9/10, 10/11, 22/23
- "The same plan gives the same result." | src/phonefleet/sim.py:88 | test_sim_is_deterministic passes
- "Sign-ins rise to 3.5 times normal for 40 minutes, and all three pools miss the target." | src/phonefleet/sim.py:23 | live page on open
- "All three pools now pass, and the fleet costs $73.6 an hour instead of $27.3." | src/phonefleet/sim.py:13 | live page with 16, 20, 40 hosts
- "At 25% growth a month, two pools are marked late" | src/phonefleet/capacity.py:84 | live capacity tab: AI workspaces and East late
- "A search in code finds a cheaper passing plan: $60.3 an hour." | src/phonefleet/capacity.py:74 | live planner, offline engine
- "tries five warm pool sizes" | src/phonefleet/capacity.py:74 | code read
- "8 sessions a host, 8 weeks to get more" | src/phonefleet/sim.py:13 | code read
- "A waiting session is timed out after 120 seconds when a slot frees up and it is still queued." | src/phonefleet/sim.py:110 | code read
- "a model reply containing a value that is not a finite number can fail the request" | src/phonefleet/sim.py:58 | fake reply {"east_hosts":NaN} raised ValueError

## Not run
- Dockerfile build: not run (no image builds in this batch).

## Pictures
- Pending: added later by script.
