# ot-inventory-defect-replay

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://ot-inventory-defect-replay-demo.tanglement.dev

![a reproduced defect with the first wrong delivery highlighted](docs/screenshot.png)

A plant or utility relies on a list of the devices on its control network. When that list is wrong, a support engineer has to prove why, often without being able to share what the customer's network looks like. This demo replays a captured stream in a sandbox, finds the exact message where the list goes wrong, tests a fix, and writes a bug report with the customer's identifiers removed. All sites, devices and tickets are invented.

## Try it

1. Choose the ticket **FED-1041** and press **Reproduce on current build**. Delivery 7 is highlighted: a controller that changed IP address was created a second time. The failed check and its SQL rows appear below the log.
2. Under **Try a fix**, tick **Identify a device by site and MAC address, not by IP address** and press **Replay with fix**. The banner reads *All checks pass on this capture*.
3. Press **Validate against all captures**. FED-1057 and FED-1062 still fail, because each needs its own fix. Tick all three boxes and validate again to see four passes.
4. Press **Build bug report**. The line above the report says 0 customer identifiers appear in it.
5. Untick **Remove customer identifiers** to see the same report with real-looking site names and addresses.

## Why it is built this way

- The consumer under investigation is a separate Go program that only reads a stream and prints state. The replay is the same code path for the current build and the candidate fix, so a pass means something.
- Each check is a SQL query over the state after every delivery. The first delivery that returns a row is the point of divergence, with no guessing from the logs.
- A fix is validated against every capture, including one with no defect in it, so it cannot quietly break ordinary traffic.
- The report swaps each identifier for a stable stand-in such as `IP-3`, so engineers outside the boundary can still tell two devices apart.

## Technical details

- Go 1.22 consumer (`main.go`), Python 3.11 with FastAPI (`/docs`), React 18 and TypeScript built with Vite.
- The captured streams carry partitions, offsets and a consumer rebalance, in the shape of a Kafka log. No broker runs.
- SQLite in memory holds the state for each check. Nothing is stored between requests.
- Tests: `go test` for the consumer, pytest for the three defects, the fixes and the report, Vitest for the outcome text. All run in CI.
- Not included: sign-in, live capture, a real broker, any cloud or compliance control. The identifier removal covers the fields in these captures and is not a general scrubber.

```sh
docker build -t ot-inventory-defect-replay . && docker run -p 8080:8080 ot-inventory-defect-replay
```
