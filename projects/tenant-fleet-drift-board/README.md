# tenant-fleet-drift-board

![Fleet board with drift, SLA burn and an agent first look](docs/screenshot.png)

When every customer runs their own instance, the on-call engineer has two questions: which instances are no longer what we think they are, and which ones are about to break their SLA. This board answers both, and gives each alert a first look before a person picks it up.

**Live:** https://tenant-fleet-drift-board.demo.tanglement.ai (all customers and data are made up; nothing real is changed)

## Try it (about 3 minutes)

1. Read the board. Instances that need a page are at the top. The drift column lists old versions, hand-set Helm values and infrastructure changed outside Terraform.
2. Press **First look** on the top row. The agent names one cause, highlights the evidence behind it and proposes one command as a dry run.
3. Press **Ask the model for a handover note**. The note is only shown if every line it cites exists and it suggests no commands; otherwise the page says why it was dropped.
4. Open the other alerts. The one that already recovered closes without paging anyone.

## Why it is built this way

- Code decides, the model only explains. Drift, error budget, cause and command are computed and tested.
- A page needs both a long and a short window burning fast, so a spike that already ended stays quiet.
- If two causes fit the evidence, the agent says so and hands off instead of guessing.
- Nothing runs without a person approving it.

## Technical details

Go standard library only, one static binary in a distroless container.

```bash
./run.sh serve   # http://127.0.0.1:8044
./run.sh test
```

- `internal/fleet`: instances and alerts, drift comparison against the release ring, multiwindow burn-rate rule, cause checks.
- `cmd/fleetboard`: HTTP API, embedded page, model call through a shared gateway (`LLM_GATEWAY_URL`) and the check on its output.
- The fleet, telemetry and commands are fixtures. There is no connection to a cluster or cloud account.
