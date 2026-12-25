# Claims

Checked against the code, a local build with video drawn by `scripts/make-media.sh`, and the Try it steps on the live address driven with Chromium.

- "**The phone picks a smaller picture when the upload slows.**" | internal/stream/sim.go:68 | Pressed Weak signal: later blocks went out at 240p. With adaptive quality off on the same weak signal, 18 of 32 seconds were lost.
- "picks the largest of three sizes that fits in 80 percent of that speed, or else the smallest" | internal/stream/sim.go:68 | Read `pick` and the `headroom` value of 0.8.
- "On the same rough 90 seconds, the adaptive phone loses 0 seconds and the fixed one loses 28." | internal/stream/sim.go:139 | Pressed Compare sender designs, on the live address too.
- "The comparison replays one fixed 90 second network, so 0 against 28 seconds describes that case only." | main.go:294 | Same run.
- "**The score on the video waits for the picture.**" | web/src/sdk/score.ts:9 | On the live address the score changed about 8 seconds after the tap.
- "**A clip is cut without re-encoding.**" | main.go:286 | On the live address a clip of 12.4 seconds at 720p played. Read the `-c copy` argument.
- "all from the lowest quality used in that window" | internal/stream/playlist.go:68 | Read `ClipPlan`.
- "A goal marked just before **End game** may get no clip" | internal/stream/playlist.go:62 | Marked a goal and ended the game at once on a local build: the clip was still waiting.
- "**The support text is chosen by fixed rules.**" | main.go:140 | Read the text at good, weak and no signal, and after recovery, on the live address.

## Not run

- The fallback player for browsers without hls.js support: only Chromium was available.
- The `git clone` line: the project was run from an existing checkout.
- The Docker image: no Docker daemon was available.

## Pictures

Pending: `docs/main.webp` and `docs/after.webp` are added later by a script.

## Unsure

Nothing.
