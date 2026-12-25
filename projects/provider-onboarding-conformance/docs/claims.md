# Claims

- "The request is served by stratus, the new provider." | src/provider_onboarding/workbench.py:34 | live: Served by stratus
- "Readiness comes from checks, not from the model." | src/provider_onboarding/workbench.py:178 | live go live; tests
- "The server refuses go live until its own report is ready." | src/provider_onboarding/workbench.py:181 | read of go_live, tests/test_workbench.py
- "The limit: the checklist lines for context window, pricing and embargo are always marked as passed." | src/provider_onboarding/workbench.py:120 | read of build_report
- "The limit: some other key formats pass." | src/provider_onboarding/router.py:7 | read of the pattern
- "Two bad rounds in a row hide a provider and two clean ones restore it." | src/provider_onboarding/workbench.py:17 | live: stratus hidden at tick 2
- "each tick probes each simulated provider, and when the probe succeeds it checks latency and 20 test prompts." | src/provider_onboarding/sim.py:100 | live tick

- "A brief longer than 600 characters is replaced by a template." | src/provider_onboarding/narrate.py:31 | read of _reject

## Not run

- none of the Try it steps; all run on the live address

## Pictures

- pending

## Unsure

- none
