# One repair ticket from a flood of network alarms

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://fiber-cut-alarms.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Syslog RFC 5424](https://img.shields.io/badge/syslog-RFC%205424-475467)](https://www.rfc-editor.org/rfc/rfc5424)

When a fiber cable is cut, every device that depended on it raises alarms. This page reads those
alarm messages and the network inventory and writes one ticket: which cable broke, which
customers are cut off and which lost their backup route. Alarms it cannot tie to that cable are
kept apart.

**Live demo: [fiber-cut-alarms.demo.tanglement.ai](https://fiber-cut-alarms.demo.tanglement.ai)**

The network, customers and alarms are made up.

![The ticket and the map after a cut](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fiber-cut-alarm-ticket/docs/main.png)

## Try it

1. Press **Find what broke**.
2. Cut a different cable, from the list or on the map.
3. Delete one router connection from the records. Fewer alarms are explained, customers drop off
   the ticket, and the page says so.

## How it decides

- A fault explains an alarm only if the alarming thing depends on it: a router connection depends
  on the cable sections it runs through, a customer line on its connections.
- The fewest faults win. Among equals, the one that leaves fewer connections silent that should
  have complained. What still cannot be told apart is shown as a tie.
- The simulator writes syslog lines and nothing else reaches the correlation.
- Every cable section is cut once by the tests: 50 cuts, the right section named alone 43 times,
  within a tie 7 times, wrong 0 times. Two cuts at once are not counted.

The approach follows public descriptions of topology-based correlation:
[RFC 9417](https://www.rfc-editor.org/rfc/rfc9417),
[RFC 8632 section 3.6](https://www.rfc-editor.org/rfc/rfc8632#section-3.6),
[OpenNMS ALEC](https://github.com/OpenNMS/alec).

## Limits

- The count covers one cable cut at a time; another, smaller fault is listed apart.
- Complete and correct inventory is assumed; the page shows what a gap does.
- No alarm collector, SNMP, ticketing system or vendor controller is connected.
- The search tries up to three faults together and is sized for a network of this size.

## Run and test

    pip install -e ".[dev]"
    pytest
    uvicorn fibercut.api:app --app-dir src --port 8080
