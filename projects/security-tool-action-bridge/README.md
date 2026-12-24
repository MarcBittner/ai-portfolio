# security-tool-action-bridge

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://security-tool-action-bridge-demo.tanglement.dev

![main screen](docs/screenshot.png)

A security engineer lets an AI agent act on the company's security tools. The agent says "isolate this laptop", but each tool knows the laptop by another name, and a reused name can cut the wrong person off. This demo finds the one machine the agent means, sends the tool its own kind of request, and checks the result before it says "isolated". The tools, machines and alerts are invented.

## Try it

1. Press **Reset sample data**, then **Run call**. The call for `LT-FIN-014` is refused: two laptops carry that name, and nothing is sent. The page shows that taking the match seen last would isolate the Payroll laptop.
2. Press **Let the agent pick again**. The target becomes the Accounts payable laptop, because it held the alert's network address at the time of the alert. The Payroll laptop held that address three days earlier. The line **Target decided by** says whether a model or a rule chose.
3. Leave **Harrier EDR will** on *act, then time out* and press **Run call**. The screen says the outcome is unknown, not failed.
4. Press **Read back**. The bridge finds its first request at the console, sends nothing twice, and shows **Isolated**.
5. Open **DC-01** on the left and press **Run call**. It is a domain controller, so the call waits for **Approve for DC-01**.

## Why it is built this way

- **A hostname never joins two records.** People reuse names. Records join on serial, machine GUID or MAC address. A GUID or MAC seen on two serials is ignored, because cloned disks and shared docking stations copy them.
- **The model proposes and code decides.** The model must name the fact that settles the target. Code accepts it only if that fact is an address lease that covers the alert time and belongs to that machine. Otherwise the rule decides, or a person does.
- **A timeout means unknown.** In this EDR a second request opens a second job, and one release then leaves the host cut off. So the bridge looks for its own reference first and sends again only if the first request never arrived.
- **"OK" is not proof.** Each tool has its own check for "in force". One of them answers 200 before the host has applied anything.

## Technical details

- Python 3.11 and FastAPI, with one static page and no front-end build.
- `records.py` maps six record formats to one data model. `resolve.py` joins them into machines. `adapters.py` holds, for each verb and tool, the request, the read-back and the proof. `engine.py` runs a call.
- The tools are simulated inside the app. They take a method, path and body and keep their own state. The timeout is simulated too, so nobody waits for it.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint, and `LLM_MODEL` is optional. Without a gateway, or when it fails, the rule in code answers.
- Tests cover joining, cloned GUIDs, contradicting serials, the wrong-laptop case, both timeouts and their recovery, release, approval, a missing tool, and rejected model answers.
- Not included: real vendor connections, sign-in, stored history, and a request that arrives after the read-back has already said it is missing. State is in memory, shared by visitors, and resets on restart.

```sh
docker build -t security-tool-action-bridge . && docker run -p 8080:8080 security-tool-action-bridge
```
