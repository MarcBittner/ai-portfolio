# Claims

Checked against a local build and, for the Try it steps, the live address driven with Chromium.

- "**Package faults warn on connected clusters and block on disconnected ones.**" | desk.go:140 | Opened Development at build 1: four WARN rows. Opened Restricted production: the same four rows say BLOCK.
- "**A rebuilt release starts again at Development.**" | desk.go:135 | After the rebuild, `promote` on staging with dev on build 1 answered 409 "held: The environment before this one runs the same build". Then sent a forged state with staging on build 2: accepted, which is the stated limit.
- "**Drift is a decision, not an automatic sync.**" | desk.go:188 | Pressed "Revert the cluster to Git": the note says the 8Gi memory limit is back and to watch tile-server for restarts. Pressed "Write the live change into Git" in another run: the drift check passed.
- "The page opens on **Restricted production**: held, 6 checks fail." | static/index.html:98 | Opened the page: the verdict reads "Restricted production: held, 6 checks fail".
- "Shows four clusters in promotion order and the build each one runs" | desk.go:16 | Counted four entries in `envs`, and four buttons on the page.
- "Limit: this covers the four package checks." | desk.go:140 | Counted the `add` calls that pass `!e.Airgap`: lines 140 to 143.

## Not run

- The `git clone` line: the project was run from an existing checkout.
- The Docker image was not built, no Docker daemon was available.

## Pictures

Pending: `docs/main.webp` and `docs/after.webp` are added later by a script.

## Unsure

Nothing.
