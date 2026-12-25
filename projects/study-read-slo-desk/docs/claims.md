# Claims and what was run to check them

Run on this code with Python 3.11 (install, tests, start) and 3.13 (the rest), and Chromium. The page's text on the live address and on a local server was the same in the five scenarios, with each change checked with the fix box both ways.

- "The headline says 1 of 5 hospitals is affected, with 4 studies delayed and 1 of them urgent." | src/readslo/engine.py:88 | chose the scenario in Chromium on the live address and read the headline
- "**An open incident holds changes that are not marked as fixes.**" | src/readslo/engine.py:117 | in the four non-normal scenarios, each of the four changes unticked: HOLD; ticked: SHIP TO ONE HOSPITAL FIRST
- "The release check treats a slowed or degraded service as an incident too." | src/readslo/engine.py:116 | AI triage and zone loss scenarios: unticked changes HOLD
- "**Outside an incident, the budget decides.**" | src/readslo/engine.py:121 | normal day: worklist change SHIP (60% left), viewer change one hospital first (15% left), ticked or not
- "With 25% or less left, the answer is not a plain `SHIP`." | src/readslo/engine.py:119 | normal day: viewer change (15% left) goes to one hospital first; read engine.py:119-126 for 0% or less: HOLD, or one hospital first for a fix
- "**One late study at night does not fire the burn alert.**" | src/readslo/engine.py:33 | called alert() with 1, 2 and 3 bad studies at night volume: quiet, quiet, pages; promtool test rules: SUCCESS
- "This one also asks for 3 bad studies in the last hour." | src/readslo/engine.py:10 | same run as the line above
- "The limit: 1 or 2 real failures stay quiet too, so a separate rule watches urgent studies waiting over 5 minutes." | src/readslo/engine.py:76 | same run; the separate rule is in observability.rules() and passes its promtool test
- "**The table is about hospitals and studies, not servers.**" | src/readslo/engine.py:57 | read the table in the five scenarios
- "The limit: counts come from fixed shares and are rounded, so a hospital can show Slow with 0 delayed studies." | src/readslo/engine.py:65 | failed release: Pine Ridge is Slow with 0; zone loss: the five hospitals are Slow with 0
- "**Alert rules and the dashboard start from the page's promises.**" | src/readslo/observability.py:37 | in a copy, changed a target in domain.py: the saved-copy test failed; ran scripts/generate.py: it passed again (another test, which depends on the old target, still failed)

## Not run

- `docker compose -f observability/docker-compose.yml up --build` exactly as printed: the image build failed here on this machine's proxy certificate. The image was built from the same `Dockerfile` with that certificate added, and the same compose file was started without `--build`, with Grafana moved to another port. Grafana loaded the dashboard and Prometheus read the desk's metrics.
- `uvicorn` was started on other ports than 8080.
- `deploy/k8s/worklist.yaml` was read and its test run, not applied to a cluster.

## Pictures

Pending: `docs/main.webp` and `docs/after.webp` are added later by a script.

## Unsure

Nothing left in the README.
