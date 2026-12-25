# Claims: battery-site-gpu-scheduler

- "Power is checked for the whole run." | internal/fleet/world.go:216 | go test ./...; live: the grocery was refused from 15:00.
- "The battery keeps a reserve." | internal/fleet/power.go:64 | TestPlacementHoldsThePowerLimit passed.
- "Jobs are shed in a set order." | internal/fleet/world.go:315 | Read the sort; live: jobs moved after Cut link. Order not separately tested.
- "A new machine passes gates before taking work." | internal/fleet/provision.go:33 | TestFaultyNodesNeverServeUntilRepaired; live.
- "The audit chain shows an edited entry." | internal/fleet/audit.go:34 | TestAuditChainCatchesAnEdit; live: chain breaks at an entry.
- "A fifth of its capacity is not drawn on to carry load." | internal/fleet/power.go:12 | Test as above.
- "The server keeps the newest 200, and a restart clears them." | cmd/server/main.go:21 | Read; not run.
- "A job may ask for 1 to 64 GPUs and 1 to 24 hours, and a copy holds up to 40 jobs." | internal/fleet/world.go:280 | Read; not run.
- "Power model: the limit is 80% of the service rating." | internal/fleet/power.go:11 | Read: the share is 0.80.

## Not run
- The session cap and the job limit were read, not run.

## Pictures
Pending.

## Unsure
Nothing.
