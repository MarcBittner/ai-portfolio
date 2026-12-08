# mesh-vpn-connectivity-debugger

A workbench for the engineer who takes the hard connectivity escalations on a mesh VPN. Give it a customer's client logs and a netcheck-style report. It says what is wrong (relay fallback and the NAT type behind it, blocked UDP, an access-policy deny, broken DNS, or a suspected product bug), writes the customer message, and proposes the fix. A fix is marked READY only after it passes checks. When the cause is a bug in the product, it builds the engineering handoff bundle instead.

**Live:** https://mesh-vpn-connectivity-debugger.demo.tanglement.ai. Three fictional customers; nothing here is real data.

## Try this (about 3 minutes)

1. Press **1. Harbor: why is sync going via the relay?** Both sites report endpoint-dependent NAT mapping, so two sites cannot punch through to each other. The page shows the evidence lines, what was ruled out, a plain-language message for the customer, and a firewall change (a single UDP port forwarded to one gateway). It is READY because six checks passed against the ports and addresses in the logs.
2. Press **2. Alder: ping works, port 5432 times out.** The logs show the database dropping one user's flow. The proposed access grant is checked by a policy simulator: the dropped flow must now work, and three protected flows (a contractor, port 22) must still be denied. Press **Try an over-broad grant** to see a wildcard grant blocked, and edit the JSON to try your own.
3. Press **3. Kestrel: routers keep dropping.** The routers' goroutine count grows until the kernel kills the process. Customer-side causes are ruled out with evidence. The engineering handoff (ticket link, timestamped evidence with node IDs, version matrix, impact, goroutine profile, proposed owning team, reproduction steps) is BLOCKED: nobody has shown a version that works, so the regression boundary is only assumed. Press **Attach the customer's reply** and it turns READY.
4. Press **4. Show the eval**: per-class numbers, 22 validator cases (including broken fixes that must stay blocked) and the gate.
5. Paste your own log lines at the bottom. Lines the rules do not recognise get "inconclusive", not a guess.

Tick the optional box to let a free hosted model word the customer message. The page says which model answered, and says so when its wording was rejected or no model was free.

## Why it is built this way

- **The code decides; the model words it.** Cause, fix and ready/blocked come from tested rules and validators. The model only rewrites the customer message, and its text is kept only if it names the cause and adds no number that is not in the facts. When the rules are inconclusive the model may suggest a theory from the fixed list and must quote a log line verbatim; that suggestion is shown as unconfirmed and never produces an artefact.
- **Everything shown has a source:** a log line number, a node ID, a netcheck field.
- **Nothing is ready without a validator pass.** A blocked handoff says what to ask the customer for.
- **Works offline.** No key is needed.

## Run locally

```bash
cd projects/mesh-vpn-connectivity-debugger
./run.sh setup
./run.sh serve     # http://127.0.0.1:8023
./run.sh test
./run.sh eval
```

## Technical details

- Python 3.11, FastAPI, pydantic; a static page with no build step; in-memory data, no database. Container: `Dockerfile`, serves on `$PORT`, `GET /health`, 256 MB.
- `netcheck.py`: parses a netcheck-style report (UDP, public endpoint, `MappingVariesByDestIP`, hairpinning, relay latencies). Endpoint-dependent mapping is classed as hard NAT, stable mapping as easy.
- `diagnose.py`: regex signatures per class over timestamped lines (`<time> <node> <message>`), a fixed priority when several match, and a goroutine-leak detector (monotone growth of at least 5x over three or more samples). Every class with no hits is listed as ruled out, with the line count it was checked over.
- `artifacts.py`: three artefacts, each with its own validator.
  - Firewall change: UDP only, a single port, the port the daemon logged as its listening port, the node's own LAN address, on a site that has hard NAT.
  - Access grant: a small policy simulator (groups, tags, users, ports). Every flow dropped in the logs must be allowed, every protected flow must stay denied, no wildcard. Reports who else would gain access.
  - Engineering handoff: ticket link, evidence lines verified verbatim against the logs with node IDs, a version matrix that needs both a bad and a working version, impact counted from the fleet, at least three causes ruled out, a growth rate measured from the logs, and an owning team derived from the top goroutine frame.
- `llm.py`: client for the shared free gateway (`LLM_GATEWAY_URL`); fallback and offline tiers are labelled, and a busy or rate-limited answer is labelled as such.
- `evaluate.py`: 23 labelled log snippets (including traps: steady goroutine counts, a leak next to relay lines, an ACL drop next to relay lines) and 22 validator cases built by mutating a correct artefact. Gate: accuracy at least 0.85, recall at least 0.66 on each class with three or more cases, no artefact wrongly marked ready, every validator case as expected. Cases were written alongside the rules, so this is a regression guard, not a benchmark. Two paraphrased logs the regex rules cannot read are kept in the set on purpose.
- Limits: signatures are regex, not semantic understanding; the logs and netcheck output are synthetic and shaped like a mesh VPN client, not captured from one; the policy simulator covers grants by user, group, tag and port only.
