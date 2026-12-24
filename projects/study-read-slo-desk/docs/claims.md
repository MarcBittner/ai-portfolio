# Claims and what was run to check them

Run on this code with Python 3.13 and Chromium, on a local server.

- "The headline says 1 of 5 hospitals is affected, with 4 studies delayed and 1 of them urgent." | src/readslo/engine.py:88 | chose the scenario in Chromium and read the headline
- "**The page counts studies, not servers.**" | src/readslo/engine.py:57 | read the table in five scenarios
- "Counts are rounded, so in a failed release the smallest hospital shows as slow with no delayed studies." | src/readslo/engine.py:65 | chose the failed worklist release: Pine Ridge is Slow with 0 delayed
- "**A release is judged by the promise it can break.**" | src/readslo/engine.py:110 | checked changes on a normal day and in incidents in Chromium; pytest
- "**One late study at night stays quiet.**" | src/readslo/engine.py:30 | called the alert with 1, 2 and 3 bad studies: quiet, quiet, pages; promtool test rules: SUCCESS
- "This one also needs at least 3 bad studies in the hour." | src/readslo/engine.py:10 | same run as the line above
- "**Losing AI triage pages nobody.**" | src/readslo/domain.py:58 | chose the scenario in Chromium: degraded, paging nobody
- "**Page and alerts share the same promises.**" | src/readslo/observability.py:37 | ran scripts/generate.py: it wrote the committed rules and dashboard again without a difference

## Not run

- The live address: this network refuses it. The Try it steps were done on a local server from the same code.
- `docker compose ... up --build` exactly as printed: the image build needs the package index, which this machine reaches only through a proxy with its own certificate. The same compose file was started without `--build`, on an image built from the `Dockerfile` with that certificate added. Grafana showed the dashboard and Prometheus read the desk's metrics.
- `deploy/k8s/worklist.yaml` was read, not applied to a cluster.

## Pictures

Pending: `docs/main.webp` and `docs/after.webp` are added later by a script.

## Unsure

Nothing left in the README.
