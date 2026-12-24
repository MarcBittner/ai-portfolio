# gpu-fabric-poc-bench

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://gpu-fabric-poc-bench-demo.tanglement.dev

![proof of concept result for a 512 GPU customer](docs/screenshot.png)

A company about to buy a network for its AI computers wants proof that it will keep them busy. This bench is for the architect who runs that proof: agree the pass marks first, size the network, test two ways of running it, and hand over one answer for the executives and one for the engineers. The customers and the traffic are invented.

## Try it

1. Press **GPU cloud, 512 GPUs**, then **Run proof of concept**. The banner reads **Recommend proceeding**. Flow-hashed ECMP fails all-to-all bandwidth, and packet spraying with flow control passes all five criteria.
2. Press **Enterprise AI team, 384 GPUs**, then **Run proof of concept**. The banner reads **Do not sign off yet**, and **Open items for product and engineering** says why: the 3:1 design is short of uplinks.
3. Set **Oversubscription (n:1)** to 1 and press **Run proof of concept** again. The same customer now passes.
4. Press **Show leaf switch config** to see BGP neighbours, queue thresholds and ports for the first leaf.
5. Press **Download PoC report** for the written readout with every target, measurement and verdict.

## Why it is built this way

- Success criteria are inputs, set before the run, so a result cannot be argued into a pass afterwards.
- Both ways of running the fabric are always tested side by side, because a customer wants the difference and not a single number.
- The model is flow level: it counts what shares each link. That is quick enough to redo in a meeting and simple enough to check by hand. It does not replace a test on hardware.
- The readout is written by code from the measured results, so the same inputs always give the same answer.

## Technical details

- Python 3.11, FastAPI REST API (`/docs`), one static page. No database and no language model.
- Sizing: rail-optimised two-tier Clos, all ports at NIC speed, 8 GPUs per server.
- Traffic: all-reduce is the next-server, same-rail step. All-to-all is 12 sampled cyclic shifts. ECMP hashes 4 queue pairs per flow with a fixed seed. Spraying treats a leaf's healthy uplinks as one pool. A step ends when its most loaded link has drained.
- Incast: a fluid queue with simplified ECN rate cuts and PFC pause, using the same loop time the headroom is sized for.
- The switch configuration is OpenConfig-shaped JSON for illustration, not a vendor's full model.
- Tests: pytest covers sizing, the effect of oversubscription, hashing and a failed uplink, incast loss, the three customers and the API.
- Not included: packet-level simulation, three-tier fabrics, pushing configuration to devices, sign-in.

```sh
docker build -t gpu-fabric-poc-bench . && docker run -p 8080:8080 gpu-fabric-poc-bench
```
