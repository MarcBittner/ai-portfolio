# Claims

Checked against a local build driven with Chromium, with video drawn by `scripts/make-media.sh`. The live address was not reachable from the network used.

- "**The phone lowers quality before it falls behind.**" | internal/stream/sim.go:68 | Pressed Weak signal: later blocks went out at 240p. With adaptive quality off on the same weak signal, 18 of 32 seconds were lost.
- "On the same rough 90 seconds, the adaptive phone loses 0 seconds and the fixed one loses 28." | internal/stream/sim.go:139 | Pressed Compare sender designs. Also ran 20,000 random networks in a throwaway test: adaptive did not lose more than fixed in one of them. The README claims only the fixed case.
- "The comparison replays one fixed 90 second network, so 0 against 28 seconds describes that case only." | main.go:294 | Same run.
- "**The score follows the video, not the clock.**" | web/src/sdk/score.ts:9 | Marked a goal at 0:18: the score changed 5.9 seconds later, when the video showed 0:18.
- "**A clip is cut without re-encoding.**" | main.go:286 | Marked a goal across a drop from 720p to 240p: one clip of 12.3 seconds, H.264 at 426x240. In 18,393 random clips no two qualities were mixed.
- "all from the lowest quality used in that window" | internal/stream/playlist.go:68 | Same clip.
- "A goal marked just before **End game** may get no clip, because its last blocks were never sent." | internal/stream/playlist.go:62 | Marked a goal and ended the game at once: the clip was still waiting 12 seconds later.
- "**The advice comes from what arrived at the server.**" | main.go:140 | Read the text at good, weak and no signal, and after recovery.
- "it knows nothing about a viewer's own connection, so it can only suggest checking it" | main.go:162 | Read: no viewer data reaches the server's advice.

## Not run

- The Try it steps on the live address: the network refused it. They were run on a local build.
- The fallback player for browsers without hls.js support: only Chromium was available.
- The `git clone` line: the project was run from an existing checkout.
- The Docker image: no Docker daemon was available.

## Pictures

Pending: `docs/main.webp` and `docs/after.webp` are added later by a script.

## Unsure

Nothing.
