# fiber-link-drain-controller

A fiber link that is slow but not down hurts every packet that crosses it, and no "link down" alert fires. This is a small Go controller that probes each link of a network, drains a degraded path when the detour can take the traffic, restores it once it proves healthy, and writes every decision to an audit trail.

**Live:** https://fiber-link-drain-controller.demo.tanglement.ai · the network, contributors and probe data are made up.

![screenshot](docs/screenshot.png)

## Try this (about three minutes)

1. **A fiber link gets slow.** The page opens here and plays. Three bad probes, the detour is checked, the link is drained, then probed and restored.
2. **One bad probe.** Watched, then dismissed. No traffic moves.
3. **A link that flaps.** It fails probation, so the next wait doubles and traffic does not bounce with it.
4. **The only way in.** Draining would cut a site off. The controller refuses and pages a person.
5. **A second failure with no room left.** The second drain would overload other links, so it is refused. It happens as soon as the first link returns.
6. **Try to edit a record.** The audit trail is hash-chained, so a rewritten record is detected.
7. **Write the note.** A small model drafts the incident note. A draft that cites no event, or states a number the trail does not contain, is thrown away.

## Why it is built this way

- Automation that drains links can cause a bigger outage than the fault. So every drain passes one check first: a path exists, the added latency is within budget, and no link on it goes over its utilisation ceiling.
- Draining is fast and restoring is slow, on purpose. One bad sample moves nothing; a link that has flapped has to stay clean for longer each time.
- When the safe answer is "do not act", the controller says why and hands it to a person.
- The model only writes prose. It cannot drain, restore or change the policy.

## Technical details

- **Controller** (`internal/ctl`): per-link state machine `healthy → suspect → drained → probation → healthy`, plus `held` when a drain is refused. Detour by Dijkstra over in-service links; utilisation counts traffic already moved by earlier drains.
- **Policy:** bad probe above 1.25x baseline latency or 1% loss; 3 in a row to drain; 4 clean to start probation and 4 more to restore, doubled per flap (capped at 8x); detour adds at most 60 ms; ceiling 80%.
- **Audit:** each record carries the hash of the one before it (SHA-256, truncated for display). This detects edits and removals inside the chain; it does not detect a chain rewritten from end to end, which needs the head hash stored elsewhere.
- **Simulator** (`internal/sim`): deterministic probe streams for five cases. Traffic is a fixed load per link moved whole onto one detour; there is no real routing protocol, flow splitting or device configuration.
- **Eval:** `go run ./cmd/linkdrain eval` checks the actions taken in each case, that no link is pushed over the ceiling and that the audit chain verifies.
- **Model:** through the shared gateway (`LLM_GATEWAY_URL`); the page names the model that answered, or says why the code's summary is shown.
- **Run locally:** `go test ./... && go run ./cmd/linkdrain` then open `http://localhost:8080`. Standard library only.
