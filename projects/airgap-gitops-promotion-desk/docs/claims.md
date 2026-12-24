# Claims

Checked against a local build driven with Chromium. The live address was not reachable from the network used.

- "**Images are read from the rendered manifests, not from a list someone keeps.**" | package.go:140 | Posted a Pod with `image`, `sidecarImage` and `B_IMAGE` to `/api/check`: the three were found. `WORKER_IMG` and an `--img=` argument were not, which is the stated limit.
- "**Package faults warn on connected clusters and block on disconnected ones.**" | desk.go:140 | Opened Development at build 1: four WARN rows. Opened Restricted production: the same four rows say BLOCK.
- "**A fix makes a new build that starts again at Development.**" | desk.go:135 | After the rebuild, `promote` on staging with dev on build 1 answered 409 "held: The environment before this one runs the same build". Then sent a forged state with staging on build 2: accepted, which is the stated limit.
- "**Drift is a decision, not an automatic sync.**" | desk.go:188 | Pressed "Revert the cluster to Git": the note says the 8Gi memory limit is back and to watch tile-server for restarts. Pressed "Write the live change into Git" in another run: the drift check passed.
- "The page opens on **Restricted production**: held, 6 checks fail." | static/index.html:98 | Opened the page: the verdict reads "Restricted production: held, 6 checks fail".
- "Shows four clusters in promotion order and the build each one runs" | desk.go:16 | Counted four entries in `envs`, and four buttons on the page.
- "Limit: this covers the four package checks." | desk.go:140 | Counted the `add` calls that pass `!e.Airgap`: lines 140 to 143.

## Not run

- The Try it steps on the live address: the network refused it. They were run on a local build.
- The `git clone` line: the project was run from an existing checkout.
- The Docker image was not built, no Docker daemon was available.

## Pictures

Pending: `docs/main.webp` and `docs/after.webp` are added later by a script.

## Unsure

Nothing.
