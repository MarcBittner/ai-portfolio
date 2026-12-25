# Claims

- "The request is served by stratus, the new provider." | src/provider_onboarding/workbench.py:34 | live: Served by stratus
- "Readiness comes from checks, not from the model." | src/provider_onboarding/workbench.py:178 | live go live; tests
- "The server refuses go live until its own report is ready." | src/provider_onboarding/workbench.py:181 | read of go_live, tests/test_workbench.py
- "The limit: the context window, pricing and embargo lines of the checklist pass without a test." | src/provider_onboarding/workbench.py:120 | read of build_report
- "An unknown check id, no check id, or more than 600 characters means a template is shown instead." | src/provider_onboarding/narrate.py:31 | read of _reject
- "It covers key prefixes such as sk and ghp followed by 16 or more characters." | src/provider_onboarding/router.py:7 | live: sample blocked
- "The limit: other secret formats pass." | src/provider_onboarding/router.py:7 | read of the pattern
- "Two bad rounds in a row hide a provider and two clean ones restore it." | src/provider_onboarding/workbench.py:17 | live: stratus hidden at tick 2
- "each tick runs a health probe, a latency check and 20 test prompts." | src/provider_onboarding/sim.py:100 | live tick

## Not run

- none of the Try it steps; all run on the live address

## Pictures

- pending

## Unsure

- none
