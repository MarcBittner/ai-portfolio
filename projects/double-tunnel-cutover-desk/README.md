# Double Tunnel Cutover Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://double-tunnel-cutover-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

For engineers who build Commercial Solutions for Classified (CSfC) networks, where two nested VPN tunnels protect
the data. Each gateway can look fine alone while the four together break the rules, and a fix in the wrong order
cuts off the far site. This app tests the four configurations as one solution and finds an order of changes that
keeps both tunnels up.

**Live demo: [double-tunnel-cutover-desk-demo.tanglement.dev](https://double-tunnel-cutover-desk-demo.tanglement.dev)**

All sites, addresses, certificates and certificate authorities (CAs) are invented.

![Both tunnels up, seven tests failing](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/double-tunnel-cutover-desk/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. Both tunnels are up, and still 7 of 14 tests fail.
2. Press **Cut power at Harbor**. Neither tunnel returns: `harbor-outer` needs a revocation list (CRL) that it can only fetch through the tunnel it is trying to start.
3. Press **Go to the order of changes** and look at **Box by box, far end first**. Step 5 takes the inner tunnel down, and someone has to travel to Harbor.
4. Press **Safe order**. All 11 steps keep both tunnels up. Open a step for its commands. **Download test report (PDF)** puts them on paper.
5. Press **Apply these steps to the lab**, then **Cut power at Harbor** again. Every test passes and both tunnels come back.

## What it does

| Part | What it does |
|---|---|
| Tunnel picture | Both tunnels and the suite in use, today or after a power cut |
| What the four configurations say together | 14 tests. A finding in a configuration shows gateway and line number |
| Configuration pane | **Edit configuration** or load a file, replace **Certificates**, or type commands and press **Try it** |
| In which order to fix it | Plays an order step by step. The arrows move a step |
| Test report | Procedure, expected result, finding and sign-off per test, then the change steps |
| CRLs, limits and site names | CRL servers, CRLs, key lifetimes, MTU and names |

## Why it is built this way

- **The solution is tested, not the box.** Proposals are matched between both ends, certificates are checked against what the peer trusts, and static routes are followed across the four gateways.
- **Offered suites count, not only the used one.** A strong tunnel still fails if one end would accept a weak suite from someone else.
- **A cold start is worked out, not assumed.** Starting from no tunnels, the app adds a tunnel only when its route and its CRL can be reached. What cannot be added is the deadlock.
- **The order comes from a search.** Each step is run on a copy of the configurations. A step that drops a working tunnel is refused, and the search tries another. It stops after 4 seconds, and steps without a safe place are listed with the reason.
- **Tunnel lines it cannot read are listed.** An IKE, IPsec, tunnel interface or certificate line that it does not understand becomes a "Check" result. Other lines, such as SNMP or user accounts, are not looked at.

![The change order, with the step that cuts off the far site](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/double-tunnel-cutover-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser page] -->|configs, certificates, CRLs| A[FastAPI]
  A --> P[IOS XE and Junos readers]
  A --> X[X.509 and CRL checks]
  P --> T[Tunnel model]
  X --> T
  T --> R[14 tests]
  T --> S[Order search]
  C[Command engine] --> S
  R --> D[PDF report]
  S --> D
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI |
| Certificates | `cryptography`, with real P-384 certificates and signed CRLs |
| Report | `fpdf2` |
| Page | HTML, CSS and JavaScript, no build step |
| Tests | pytest, ruff |

## Run it

Needs Python 3.11 or later.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
python -m ruff check src tests
pytest -q
uvicorn twotunnel.main:app --port 8080
```

## Technical details

- **Privacy:** the input travels with each request and the server stores none of it. The browser tab keeps a copy for a page reload. Use lab configurations.
- **Input:** Cisco IOS XE running configurations with tunnel interfaces, and Junos `display set` output. Crypto maps, VRFs, OCSP and intermediate CAs are not evaluated.
- **Rules:** requirement numbers come from published excerpts of the CSfC packages. The full texts were not available while this was built: compare the tests with your version. The CRL limit of 31 days is taken from a rule on how often a CA publishes. Only inbound Black filters are read.
- **Suite:** AES-256, SHA-384 or stronger, and Diffie-Hellman group 15, 16 or 20 (CNSA 1.0). Post-quantum key exchange (CNSA 2.0) is not covered.
- **Model:** results come from text, not from devices. The model assumes that a power cut clears stored CRLs, that the Black network carries traffic, and that gateways at the other site are managed through the tunnels.
- **Lab CAs:** their keys are derived from a public label, so a restarted server can still issue under them. For any other CA, the plan asks its operator for the certificate.
- **Tests:** packet sizes, deadlocks, expiry days, lockouts and rollbacks are checked against cases worked out by hand.
- **Not included:** connecting to gateways, wireless and remote access.
