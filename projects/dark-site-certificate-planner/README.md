# Dark Site Certificate Planner

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://dark-site-certificate-planner-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A CSfC site reaches its hub through two tunnels, one inside the other, each with its own CA. When one
certificate, CA or CRL runs out, the site goes dark, and the tunnel that could carry the new file is
gone too. This app reads the real files, finds the day each site goes dark, and plans the work that
prevents it.

**Live demo: [dark-site-certificate-planner-demo.tanglement.dev](https://dark-site-certificate-planner-demo.tanglement.dev)**

The sites, gateways and house rules are invented. The certificates and CRLs are real X.509 files made for this app.

![The day the first site goes dark, and what happens to each site when nothing is done](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/dark-site-certificate-planner/docs/screenshot.png)

## Try it

1. Read the first line. RIDGE goes dark on Feb 9, 2027, though its own certificates run until September. Its CRLs are loaded by hand, and they end first.
2. Press **Renew by end date**. All three sites still go dark: the hub gets its new certificate before CEDAR and FLINT trust the new CA.
3. Press **Follow the plan**. No site goes dark.
4. Under **Work orders of the plan**, set the day of RIDGE-1 to 02/04/2027 and press Enter. That is one day after its latest safe day, and RIDGE goes dark for two days. Press **Back to the plan**.
5. Under **What would save trips**, press **Plan with this** next to "RIDGE loads its CRLs itself". 7 trips become 1. **Write the work orders** gives the list as text.

## What it does

| Part | What it does |
|---|---|
| The three futures | Nothing is done, renewal by end date, and the plan, day by day for each site |
| Work orders of the plan | Day, latest safe day, steps, and when to ask for a trip. Each can be moved or left out |
| What would save trips | Trips, against the days a stolen gateway may still be accepted |
| Wrong whatever the date | A CA trusted by both tunnels, a weak certificate or CA, a certificate that outlives its CA |
| Gateways | What the certificate says and how long it really works. Paste your own PEM files here |
| Sites and rules | How each site is reached, the rules, and the whole network as one file |

## Why it is built this way

- **It asks what a gateway asks.** For each day it checks the path to a trusted CA, the dates of every certificate on it, and the CRLs, in both directions and for both tunnels. A test puts the same questions to OpenSSL and expects the same answers. OCSP and name constraints are not checked.
- **The order of a new CA matters more than the date.** The hub trusts the new CA first, then each site gets the trust and its certificate in one visit, and the hub's own certificate comes last. The plan sets up its own new CA and does not go on with a change that is half done.
- **Work can lock itself out.** A site that is reached only through its tunnel cannot be repaired once the tunnel is down. The app plays the work orders one after the other and refuses those that cannot be done any more. It knows one way into each site.
- **Fewer trips have a price.** A CRL that lives longer saves trips, but a visited site may accept a stolen gateway for longer. The table shows both. The limit that your approved solution sets is not in the app.

![The work orders with one trip moved a day too late](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/dark-site-certificate-planner/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser: network, rules, changes] -->|JSON with PEM files| A[FastAPI]
  A --> R[Reader: certificates, CRLs, signatures]
  R --> P[Planner]
  R --> S[Day by day simulation]
  P -->|work orders| S
  S --> T[Trust check, both tunnels, both directions]
  S -->|dark days, blocked work, latest safe days| B
```

## Stack

| Layer | Choice |
|---|---|
| API and planner | Python, FastAPI, Pydantic |
| Certificates and CRLs | cryptography |
| Screen | HTML, CSS and JavaScript without a framework |
| Tests | pytest, and the OpenSSL command line to compare with |

## Run it

Python 3.11 or newer.

```bash
cd projects/dark-site-certificate-planner
pip install -e ".[dev]"
pytest -q
uvicorn darksite.main:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** the server keeps nothing between two requests. The browser remembers your input. A private key is refused.
- **Days:** days are UTC. A site that is dark at any moment of a day is dark on that day, so work on the day a certificate ends is too late. Work of one day follows the order of the list.
- **Latest safe day:** found by moving one work order later while the others stay.
- **Limits:** 20 sites with two gateways each, 365 days, 600 KB of input. Latest safe days are worked out for up to 40 work orders.
- **Sample files:** made by `tools/make_sample.py`, private keys thrown away.
- **Not included:** a connection to a gateway or a CA, emergency trips to a dark site, and two gateways for one tunnel. A gateway that fetches its CRLs itself is taken to have a current one. The rules are house rules, not a quote of an official document.
