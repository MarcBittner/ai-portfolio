# Claims

Checked against a local build driven with Chromium. The live address was not reachable from the network used.

- "**A retry does not count people twice.**" | internal/sync/reviewed.go:19 | Ran 9 audience and channel pairs with 16 fault combinations each: the reviewed worker passed Idempotency in all 144. The draft with only the timeout: 100 people twice.
- "**Progress is saved after the channel confirms.**" | internal/sync/reviewed.go:31 | Draft with only the crash: 100 missing. The reviewed worker fails Data correctness in 18 of the 144 runs, those with a crash and opt-outs and no rule edit, with 3 people missing each time. This is the stated limit.
- "so three people fall between them" | internal/sync/reviewed.go:9 | Default audience and channel, crash and opt-outs ticked: holds 1,862, should hold 1,865. Repair drift added 3.
- "**An opt-out is also a removal.**" | internal/sync/reviewed.go:34 | The reviewed worker passed Privacy in all 144 runs.
- "**An edited rule restarts the sync.**" | internal/sync/reviewed.go:11 | The reviewed worker passed Concurrency in all 144 runs. The record is the `acked` map in run.go:63, which is the stated limit.
- "It has already run `First draft by a coding agent` with all four faults ticked. Four checks say FAIL, and the ad platform holds 1,765 people where 1,278 belong." | internal/sync/run.go:140 | Read from the page on load.
- "The list is corrected: 69 people added, 556 removed. Idempotency still fails, because an upload that was already counted twice cannot be taken back." | internal/sync/run.go:186 | Pressed the button and read the result.
- "The first draft sends no key, so 100 people are counted twice on a timeout alone." | internal/sync/draft.go:18 | Ran the draft with only the timeout.
- "A crash between the send and the save is not simulated." | internal/sync/reviewed.go:20 | Read: the only crash call comes before the send, in both workers.

## Not run

- The Try it steps on the live address: the network refused it. They were run on a local build.
- The `git clone` line: the project was run from an existing checkout.
- The Docker image: no Docker daemon was available.

## Pictures

Pending: `docs/main.webp` and `docs/after.webp` are added later by a script.

## Unsure

Nothing.
