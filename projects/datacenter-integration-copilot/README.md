# datacenter-integration-copilot

An integration copilot for the first week at a customer's data center. Give it a site's device list, a few recorded telemetry samples and the network config; it proposes the integration, checks it against the recordings, and explains why a silent device is silent.

**Live:** not deployed yet. Run it locally (below). Synthetic, fictional sites; nothing here is real customer data.

## Try this (about 3 minutes)

1. Open the page and press **1. Harbor: build the integration**. A clean site: tasks with owners, risks with the notes or devices they came from, and an integration marked READY only after every check passed.
2. Press **2. Northfield: why are the PDUs silent?** The integration is BLOCKED, never marked ready. The diagnosis reads the packet summary and finds the firewall drop, quotes the log lines, and writes the exact rule to ask the network team for.
3. Press **3. Lakeside: unknown chiller model**. The device is not in the library, so the register scaling is inferred from the recorded samples, labelled as inferred, and still has to pass the range check.
4. Press **4. Show the eval**: per-cause numbers, the cases it gets wrong, and the gate.
5. Paste your own log lines into step 3 and press Diagnose. Ambiguous input gets "inconclusive", not a guess.

Tick the optional box to let a free hosted model propose the scaling and word the explanations. The page says which model answered, and says so when its answer was rejected.

## Why it is built this way

- **The code decides; the model proposes.** Whether an integration is ready, and what the root cause is, come from tested rules. A model's scaling proposal is accepted only if the same range check passes on the recorded samples; its wording is kept only if it cites the evidence the rules found.
- **Everything shown has a source.** Every risk lists the note, device or config line it came from.
- **Works offline.** No key is needed; the free model is an optional switch.

## Run locally

```bash
cd projects/datacenter-integration-copilot
./run.sh setup
./run.sh demo      # three sites in the terminal
./run.sh serve     # http://127.0.0.1:8021
./run.sh test
./run.sh eval
```

## Technical details

- Python 3.11, FastAPI, pydantic; static page, no build step. In-memory data, no database. Container: `Dockerfile`, serves on `$PORT`, `GET /health`.
- `catalog.py`: device library (BACnet/IP, Modbus TCP, SNMP models) with point addresses, scale, unit and physical range.
- `integrate.py`: builds the artefact; for models outside the library it infers the scale that puts the recorded values inside the plausible range for that quantity. `validate` runs per point (at least 3 samples, scaled values inside range) and per device (DNS record and resolver reachability, VLAN or firewall rule from the collector, default deny).
- `diagnose.py`: regex signatures over packet-summary lines (firewall drop, DNS failure, ARP no reply, TCP reset, SNMP authentication failure, Modbus exceptions 02 and 0B, BACnet broadcast not routed, MTU). Layered priority (DNS before ARP before firewall before protocol); lower-layer causes are listed as also seen. No signature gives `inconclusive`.
- `plan.py`: risks derived from notes, inventory and config, each with sources; tasks with owners.
- `llm.py`: client for the shared free gateway (`LLM_GATEWAY_URL`, `POST /v1/chat/completions`), the visitor id is forwarded. `x_tier` fallback or offline answers are labelled as small-model answers.
- `evaluate.py`: 20 labelled logs across 11 classes (including two multi-cause and two hard cases the rules miss), 10 validator cases (wrong scales, removed firewall rule, missing DNS record, missing samples) and risk checks. Gate: accuracy at least 0.9, no artefact wrongly marked ready, every risk sourced. The cases are authored alongside the rules, so this is a regression guard, not a benchmark.
- Limits: the network model is a flat VLAN/firewall table, not a full routing simulation; BACnet discovery and SNMPv3 are represented only through the log signatures.
