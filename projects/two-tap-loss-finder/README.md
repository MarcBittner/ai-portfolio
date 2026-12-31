# Two-tap loss finder

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://two-tap-loss-finder.demo.tanglement.ai)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A customer says their cloud desktop is freezing. This app compares a packet capture taken at
the data center edge with one taken at the customer's office, and says where the time goes:
the carrier, the packet size, a full queue, the server, or nowhere. It then writes the note to
the customer, the carrier ticket, the router change and the way back.

**Live demo: [two-tap-loss-finder.demo.tanglement.ai](https://two-tap-loss-finder.demo.tanglement.ai)**

All customers, carriers, addresses and traffic are made up.

## Try it

1. Press **Start tour**, or pick a ticket and press **Compare the two captures**.
2. **Desktops freeze** ends at the carrier, **Opening files hangs** at the packet size, **Choppy every morning** at a queue.
3. **"The network is slow" again** is not the network: the server answers late.
4. Press **Replay the minute with the change** to see the same traffic with the fix in place.
5. Download both captures and open them in Wireshark.

## How it decides

| Verdict | Rule |
|---|---|
| Packet size | Every packet over 1400 bytes is lost and no smaller one is |
| Carrier path | At least 0.5% of the packets that left the data center never arrive |
| Queue | One-way time in some five-second span is over four times the baseline and 50 ms above it |
| Server | Median time from request arriving to reply leaving is over 500 ms |
| Healthy | Nothing lost and none of the above |
| Unknown | Anything else |

Packets are matched between the two files by addresses, ports, IP identification and sequence number.

## Limits

- The traffic is generated. The replay is the same generator with the fault removed, not a measurement on a router.
- One-way time assumes both capture points have synchronised clocks.
- Only TCP over IPv4 in the classic pcap format is read, and there is no upload.
- The router commands have not been run on hardware.

## Run it

```bash
cd projects/two-tap-loss-finder
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn twotap.api:app --port 8080
```
