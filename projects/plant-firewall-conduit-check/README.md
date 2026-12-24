# plant-firewall-conduit-check

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://plant-firewall-conduit-check-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A plant keeps its office network apart from the equipment that runs the process. One hurried firewall rule can
join them. Another can look right and do nothing. This demo reads a proposed change in the firewall's own
command language before it is applied. It says what traffic the change opens outside the approved paths, whether
the job on the ticket can be done, and whether a flow the plant needs would stop.

**Live demo: [plant-firewall-conduit-check-demo.tanglement.dev](https://plant-firewall-conduit-check-demo.tanglement.dev)**

The plant, addresses and ticket are invented.

![The request is blocked: one packet from the office network reaches a controller](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/plant-firewall-conduit-check/docs/screenshot.png)

## Try it

1. Press **Check change**. The result reads **BLOCKED**. It names one packet, `10.10.50.23` to `10.20.0.11` on tcp/502, accepted by policy 8. It lists the 4 devices the rule reaches, the safety PLC among them. The zone table shows **VIOLATION** from Enterprise IT to Fueling cell.
2. Press **Quick fix: move below the deny**. The result reads **NOT READY**. Policy 8 never matches a packet, because policy 5 above it takes the traffic first. The ticket is not met.
3. Press **Fix through the jump host**. The result reads **PASS**. The integrator reaches the fill PLC through the jump host, and the 4 required flows still work.
4. Press **Apply to sample firewall**. **Running policies** now has policy 8, `INTEGRATOR-TO-JUMP`, and a **Rollback script** appears.
5. Under **Policy lookup**, press **Look up**. The laptop still cannot reach the safety PLC: **DENY** by policy 5 `DENY-IT-TO-OT`.

You can also edit **Proposed change** and check your own text. **Reset sample data** starts again.

## What it does

| Part | What you see |
|---|---|
| Proposed change | FortiOS commands for policies, addresses, services and groups |
| Zone to zone | For each pair of zones: closed, open inside a conduit, or a violation |
| Running policies | The sample firewall, in the order it reads its rules |
| Policy lookup | The policy that decides one packet |
| Approved conduits | The paths the plant has agreed to, with addresses and ports |

![After the fix: the jump host change passes and can be applied](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/plant-firewall-conduit-check/docs/detail.png)

## Why it is built this way

- **It computes the traffic instead of testing sample packets.** Each policy is a block of sources, destinations and services. Taking away the blocks above it leaves what that policy decides, so a port nobody thought to test still shows up. Limit: it covers TCP, UDP and ICMP between the five declared subnets.
- **A setting it does not model stops the check.** A negated address, a user group or a routing command gives an error with its line number. Skipping the line could make a wrong verdict look sure. Limit: settings that do not change matching, such as comments, logging and `nat`, are read and ignored.
- **Safe is not enough to pass.** A change must also meet the ticket, keep the required flows and add no rule that is hidden by others. Limit: the ticket and the required flows are fixed in code.
- **Apply checks again on the server.** It refuses a change that does not pass, or that was checked against an older config. Limit: it changes a sample in memory, not a firewall.

## Architecture

```mermaid
flowchart LR
  B[Browser] -->|change text| A[FastAPI: app.py]
  A --> F[fortios.py: read the commands]
  F -->|not modelled| E[Error with line number] --> B
  F --> Z[analyze.py: first match, zone by zone]
  Z --> R[review.py: conduits, ticket, required flows]
  R -->|verdict| B
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Screen | HTML, CSS and JavaScript, no build step |
| Tests | pytest |
| Packaging | One Docker image |

## Run it

Needs Docker. The app then answers on http://localhost:8080.

```bash
docker build -t plant-firewall-conduit-check .
docker run -p 8080:8080 plant-firewall-conduit-check
```

Tests need Python 3.11:

```bash
pip install -e ".[dev]"
pytest -q
```

## Technical details

- **Sample plant:** `sample.py` holds the zones, conduits, required flows, ticket and running config.
- **State:** a cookie gives each visitor their own sample firewall, held in memory. A restart brings back the start. With more than 200 visitors who applied a change, the oldest one starts again.
- **Limits:** a change can have 8,000 characters. One that splits into too many address and port blocks is refused, so a check does not hang.
- **Tests:** first match and hidden rules, a widened group, a broken flow, refused settings, rollback, separate visitors, and random configs where the block arithmetic must agree with single packets.
- **Not included:** a connection to a firewall, routing, NAT, IPsec, SD-WAN, HA, VDOMs, IPv6, FQDN objects and security profiles. An accept rule that uses an address outside the declared subnets is not passed. The address `all` is judged only inside those subnets. The order in which a script creates its objects is not checked.
