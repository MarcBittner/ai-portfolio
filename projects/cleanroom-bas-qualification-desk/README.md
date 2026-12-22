# cleanroom-bas-qualification-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://cleanroom-bas-qualification-desk-demo.tanglement.dev

![alarm trend and diagnosis for a stuck damper](docs/screenshot.png)

A biotech cleanroom must stay at higher pressure than the rooms around it, and nobody may change the control system without proof that it still works. This desk finds the cause of a fault, then takes a control change through tests, traceability and approval. The plant is simulated and all data is invented.

## Try it
1. Leave **Return damper actuator stuck open** selected and press **Inject fault and trend 15 minutes**. Room pressure dips, an alarm appears, and the page names the likely cause, the readings behind it and a work order.
2. Select **Room pressure transmitter drifting high** and press the button again. The transmitter still reads 15 Pa, but the reference gauge reads 7 Pa.
3. Press **Execute all protocols**. One installation test and four operating tests run and record what they saw. All pass.
4. Press **Remove the door interlock**, then **Release change**. Every earlier result is STALE and the release is refused. Press **Execute all protocols** again: test OQ-04, the nuisance alarm test, fails.
5. Press **Reject change**, then **Soften the pressure loop (lower gain)**, **Execute all protocols** and **Release change**. It is released, and the traceability matrix and audit trail show each step.

## Why it is built this way
- Test results are tied to a fingerprint of the configuration, so results from an old setup can never release a new one.
- A release is refused by the server, not just hidden by the page.
- Each likely cause shows the checks it met, so a technician can argue with it.
- The audit trail is hash-chained, so a later edit is visible.

## Technical details
- Python 3.11, FastAPI, one JavaScript page. State is in memory per browser session.
- `plant.py`: air handler model, two PI loops with anti-windup, BACnet-style point list and delayed alarms. `diagnose.py`: causes and their checks. `qualify.py`: requirement to specification to test links and the protocols as code. `store.py`: change control and audit chain.
- Tests (pytest): healthy plant stays quiet, each fault is alarmed and diagnosed, a bad change cannot be released, the audit chain links, the API flow.
- Not included: real BACnet or Modbus, vendor platforms, sign-in. It illustrates a computer system validation flow and is not a validated system.

```sh
docker build -t cleanroom-bas-qualification-desk . && docker run -p 8080:8080 cleanroom-bas-qualification-desk
```
