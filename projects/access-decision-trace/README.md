# access-decision-trace

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://access-decision-trace-demo.tanglement.dev

![sign-in trace screen](docs/screenshot.png)

A security team at a broadband provider hears "why can't I get in?" all day, and has to tighten access without stopping field crews from working. This demo shows why each staff sign-in was allowed or denied, what a stricter software allow list would break before it is switched on, and which sign-ins look like an attack. The company, people, devices and events are invented.

## Try it

1. The page opens on **luis.ortega**, denied the field service tickets. One check failed: his endpoint sensor is degraded. Press **Simulate fix** and the decision turns to **ALLOW**.
2. Press **Trace** on **noor.haddad**. Two checks failed. Press the first **Simulate fix** (group membership) and the decision becomes **STEP UP**, because a text message code is not enough for the network console.
3. Open **Application control rollout** and press **Switch ring to Block**. It is refused: the fiber splice tool and the provisioning script would stop.
4. Press **Allow publisher**, then **Allow file hash**. The ring reads **Ready to block**. Press **Switch ring to Block** again to see the policy, with everything else denied by default.
5. Open **Detections**. Three are found. On the **sam.webb** card press **Open the sign-in trace** to see the identity, device and endpoint checks for that sign-in.

## Why it is built this way

- Every check runs, not only the first that fails. A help desk can then fix everything in one call, and each fix has a named owner.
- The worst result wins. A step-up can never hide a deny.
- Block mode is refused while a business program would stop or an unwanted one is allowed. The usual way an allow list fails is by breaking someone's work on day one.
- Detections sit next to the sign-in trace, because one event log rarely explains an incident without the device's state.

## Technical details

- Python 3.11, FastAPI (`/docs`), plain HTML and JavaScript. No database and no language model.
- `policy.py` decides sign-ins, `appcontrol.py` previews the rollout, `detections.py` maps events to Google SecOps UDM field names and runs three rules.
- The server keeps no state. Simulated fixes and allow rules travel with each request, so visitors do not affect each other.
- Tests cover each sign-in decision, the order of step-up and deny, the Block guard, and the detections including a near miss. They run in CI.
- Not included: live Okta, CrowdStrike or Google SecOps connections. The YARA-L text has not been run in Google SecOps; Python applies the same logic here. The policy output is not CrowdStrike's API format. No sign-in to the demo itself.

```sh
docker build -t access-decision-trace . && docker run -p 8080:8080 access-decision-trace
```
