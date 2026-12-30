# BGP Service Address Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://bgp-service-address-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An on-premises Kubernetes cluster gives its public services addresses with MetalLB, and tells the edge routers
about them with BGP. The mistakes stay hidden until a node is drained for an upgrade or a router restarts. This
app reads the cluster objects, the router lines and the DNS records, takes each node and router away on paper,
and names the line to change.

**Live demo: [bgp-service-address-desk-demo.tanglement.dev](https://bgp-service-address-desk-demo.tanglement.dev)**

All names, addresses and configs are made up. Nothing connects to a real network.

## Try it

1. The sample opens at "Not safe to upgrade: 8 of 21 cases leave an address unreachable".
2. Press **Show me around** for a four-step tour.
3. Press **Apply fix** on the first finding until none is left. The banner turns to "All 21 cases stay reachable".
4. Press **Reset sample data**, open **Router BGP lines**, change a `remote-as`, and press **Check my configs**.

## What it reads

- Kubernetes and MetalLB YAML: Node, Service (LoadBalancer), Pod, IPAddressPool, BGPPeer, BGPAdvertisement.
- Router lines in FRR syntax: `router bgp`, `neighbor ... remote-as`, inbound `prefix-list` or `route-map`,
  `maximum-paths`, `no bgp ebgp-requires-policy`, `ip prefix-list`. Lines it does not know are listed.
- DNS `A` records.

It does not read BFD or timers, layer 2 mode, BGP communities or firewall rules, and it does not say how long a
changeover takes. A drained node loses its speaker and its pods at once, before new pods start.

## Run it

```sh
pip install -e '.[dev]'
pytest
uvicorn svcaddress.main:app --port 8080
```
