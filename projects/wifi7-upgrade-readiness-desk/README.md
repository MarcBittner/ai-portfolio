# Wi-Fi 7 upgrade readiness desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://wifi7-upgrade-readiness-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)

A customer has approved new Wi-Fi and hopes to keep the switches they own. This app is for the network
systems engineer who has to answer that. It plans the access points, checks each switch, sets out who may
reach what, and shows how a cloud rollout would go.

**Live demo: [wifi7-upgrade-readiness-desk-demo.tanglement.dev](https://wifi7-upgrade-readiness-desk-demo.tanglement.dev)**

All sites, equipment and figures are invented.

![The school site: access points per area, warnings, and the three Wi-Fi generations side by side](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/wifi7-upgrade-readiness-desk/docs/plan.webp)

## Try it

1. The page opens on **Ridgeline High School**. The red line says the upgrade does not work yet and names two switches.
2. Press **Switch check**. Each switch shows free ports, **PoE budget**, **PoE class**, port speed and uplink, with the numbers behind each result.
3. Press **Replace only the failing switches**. The line turns green and the bill of materials gains the new switches. Press **Write customer summary** for a short note.
4. Press **Zero Trust access**, leave **From** on Guests and **To** on File and print servers, and press **Test**. The result is BLOCKED, with the rule that blocks it.
5. Press **Keep all current switches**, then **Cloud rollout** and **Run zero-touch rollout**. The pilot closet raises alerts and the second wave is not released.

Then change **Customer site** to Northgate Distribution. Only the small office switch needs to change.

## Screens

| Screen | What it does |
|---|---|
| Wi-Fi plan | Access points per area, what set each count, channel reuse, and Wi-Fi 6, 6E and 7 side by side |
| Switch check | Ports, power budget, power class, port speed and uplink for each switch, plus a bill of materials |
| Zero Trust access | Roles with VLAN, sign-in method, QoS marking and allowed destinations, a connection test and a template |
| Cloud rollout | Serial claim, template and firmware in two waves, with the alerts a cloud dashboard would raise |

## How the AI is kept honest

The model writes one thing: the customer summary.

- **Plans and verdicts come from code.** Access point counts, switch checks and access rules are small tested functions. The model does not set them, but the planning figures they use are assumptions.
- **A summary with a new number is dropped.** Its numbers must appear in the facts it was given. A wrong sentence with no number in it can pass this check.
- **A summary that disputes the switch check is dropped.** It has to name each switch that changes and may not call the current ones enough. This is a text match, so unusual wording could slip by.
- **The page works without a model.** A template built from the plan takes its place and the page says so.

![The switch check for the school: power budget and power class fail on both closets](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/wifi7-upgrade-readiness-desk/docs/switches.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI app]
  A --> E[Planning engine]
  E --> D[(Sites and equipment in code)]
  A --> S[Summary writer]
  S -->|facts only| G[Model gateway]
  S --> C[Number and verdict checks]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic |
| Page | One static HTML file with plain JavaScript |
| AI | An OpenAI-compatible model gateway, set with `LLM_GATEWAY_URL` |
| Tests | pytest and ruff |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/wifi7-upgrade-readiness-desk
pip install -e ".[dev]"
pytest -q && ruff check src tests
PYTHONPATH=src uvicorn wlanready.api:app --port 8080
```

## Technical details

- **Access point count:** the largest of three figures: floor area by wall type, active devices at 40 per access point, and busy-hour traffic against the throughput assumed for the channel width.
- **Channels:** non-overlapping counts for the United States 5 GHz and 6 GHz bands. A width is flagged when a channel is reused more than twice in one area.
- **Power:** a port supplies 15, 30 or 60 watts by class. A Wi-Fi 7 access point here wants 802.3bt and runs with reduced radios on less.
- **6 GHz:** it requires WPA3 or enhanced open (OWE), so devices limited to WPA2 get a network name on 2.4 and 5 GHz.
- **Template:** generic switch syntax for reading, not for pasting into a device.
- **Privacy:** nothing is stored. Each request is computed from the choices sent with it.
- **Limits:** there is no floor plan or radio survey here, and no real cloud controller. A measured survey with a planning tool comes before an order.
