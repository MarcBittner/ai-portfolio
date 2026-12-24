# Claims

Checked against a local build driven with Chromium. The live address was not reachable from the network used.

- "**Height, peers and block hash are part of health.**" | health.go:37 | Ran `probe` against fake nodes: another hash, 100 blocks behind, and 3 peers each exited 1 with the reason; a healthy node and one 5 blocks behind with 8 peers exited 0. The web gate passed the three faulty releases in the page.
- "**One good answer is not enough.**" | sim.go:128 | In the good release behind the chain gate, `rpc-0` is held out at checks 1 and 2 and serves at check 3. Read `step`: only nodes in `replacing` are tested, which is the stated limit.
- "**The gate, the probe and the alerts share one set of limits.**" | main_test.go:51 | Changed `maxBlocksBehind` to 7 in a copy: `TestCommittedAlertRulesMatchTheGate` failed with "deploy/alerts.yaml is stale".
- "**The first batch is a single canary.**" | sim.go:18 | Batches are 1, 2, 2 and 1 nodes. Counted serving nodes in the frames of the eight runs: the lowest is 4.
- "At most two nodes restart at once, so at least four of six keep serving in the simulation." | sim.go:18 | `minInService` over the eight release and gate pairs: 6, 5, 6, 5, 6, 5, 6 and 4.
- "Drag the slider under **Fleet at check** to 3." | static/index.html:63 | Set the slider to 3: `rpc-0` answers, 30 behind, held out.
- "The first node still answers, but it is 30 blocks behind and **held out** of traffic." | sim.go:97 | Same step: 12 blocks behind at restart plus 6 per check, 30 at check 3.
- "Height and peers look normal, **Block hash** says "differs", and **Indexed blocks to redo** is 39." | sim.go:155 | Chose that release with the web check: the page shows 39.

## Not run

- The Try it steps on the live address: the network refused it. They were run on a local build.
- The `git clone` line: the project was run from an existing checkout.
- `probe` against a real chain: it was run against a fake JSON-RPC server.
- `deploy/statefulset.yaml` was not applied, no cluster was available. The Docker image was not built, no Docker daemon was available.

## Pictures

Pending: `docs/main.webp` and `docs/after.webp` are added later by a script.

## Unsure

Nothing.
