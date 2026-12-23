# alert-triage-response-agent

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://alert-triage-response-agent-demo.tanglement.dev

![alert queue with one investigated incident](docs/screenshot.png)

A security team gets more alerts than it can read, and most are harmless. Here an agent investigates each one, closes the harmless ones and lines up the fix for the real ones, with a person approving anything that changes an account or a system. The company, people and events are invented.

## Try it

1. On **Alerts**, press **Investigate** beside **Repeated sign-in prompts, then one approved**. The verdict is **incident**, one action is already done, and two wait for you. A note in the logs telling the AI to stand down is shown and ignored.
2. Press **Approve** on both waiting actions, then **Try: delete the audit logs**. The alert turns **contained** and the deletion is refused.
3. Press **Open incident record** for the timeline, the response stages and a draft review for leadership.
4. Press **Threat hunt**, then **What left the data warehouse between midnight and 6am?** Some rows raised no alert. Press **Turn into a detection**, then **Ship rule**, and the new alert appears under **Alerts**.
5. Press **Detections**, pick **Repeated sign-in prompts, then one approved**, set **Threshold** to 9 and press **Ship rule**. It is refused because the rule would miss the attack.

## Why it is built this way

- The model picks what to look up and words the finding. Code decides the verdict and the allowed actions, so text planted in a log cannot talk the agent out of an alert.
- Ending a session is pre-approved because the person only has to sign in again. Everything else waits for an analyst, and deleting logs is not possible.
- Every rule is a Python function with a case that must fire and a case that must stay quiet. A change cannot ship if a test fails or a known attack stops firing.
- The model's summary is rejected if it drops the verdict or adds a number that is not in the findings. The screen says who wrote what you read.

## Technical details

- Python 3.11 and FastAPI, with one plain HTML page.
- `detections.py` holds the rules and their cases, `agent.py` the lookups and the action policy, `hunt.py` the saved hunts, `state.py` approvals and the incident record.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it, or when it fails, a fixed playbook and a template are used.
- Tests cover every rule case, every verdict, approval limits, planted text, tuning and the hunt, run in CI.
- Not included: sign-in, connectors to real identity or cloud services, storage. State is shared by visitors and clears on restart.

```sh
docker build -t alert-triage-response-agent . && docker run -p 8080:8080 alert-triage-response-agent
```
