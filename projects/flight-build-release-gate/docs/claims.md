# Claims checked

- "A passing run on the wrong bench does not count." | src/buildgate/core.py:55 | LEO shows 42/42 passed and fail on a debug bitstream; after reapply it stays failed until Run bench tests
- "The server refuses to promote a blocked build." | src/buildgate/core.py:105 | posted promote for uav-datalink: 409 naming the two failed checks
- "A pipeline step applies the same check code." | src/buildgate/cli.py:15 | ran the cli for all three programs: exit 0, 1, 1
- "A log suggestion points at its line." | src/buildgate/core.py:28 | opened UAV datalink radio: line 3 marked with a cause
- "A rollback needs a name and a reason." | src/buildgate/core.py:120 | tests/test_gate.py rolls back without a reason and is refused; rollback of a blocked program was accepted

## Not run

- The live demo address: this session's network refuses the host. The Try it steps were walked in a browser against the app run locally.
- Docker build and run.

## Pictures

- docs/main.webp and docs/after.webp: pending.

## Unsure

- None.
