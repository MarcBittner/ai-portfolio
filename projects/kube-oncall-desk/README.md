# On-Call Desk for Kubernetes Support

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://kube-oncall-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)

A support engineer on call has to find why a customer's app is down, fix it safely and
explain it. This app is a practice shift: seven tickets, each with a simulated server
cluster you can inspect and change.

**Live demo: [kube-oncall-desk.demo.tanglement.ai](https://kube-oncall-desk.demo.tanglement.ai)**

The customers, tickets, clusters and earlier ticket counts are invented.

![A ticket with its diagnosis and the evidence behind it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/kube-oncall-desk/docs/main.webp)

## Try it

1. Under **Queue**, press the ticket **Customers see 502s since the 14:02 deploy**. Open **Diagnosis** and press **Run triage**. The cause reads "Readiness probe checks a port the app is not listening on".
2. Open **Fix**. Press **Apply** beside **Raise readiness initialDelaySeconds to 60**. It answers "No change". Then try **Remove the readiness probe so pods go Ready**, which is refused.
3. Apply **Point the readiness probe at the port the app listens on (3000)**. The banner changes to "Cluster healthy".
4. Open **Reply and feedback**. Press **Draft reply from diagnosis**, then **Approve and mark sent**, then **Relay to engineering**.
5. Press **Shift handoff** to read what the next engineer gets. **Reset shift** starts over.

## What it does

| Screen | What happens there |
|---|---|
| Queue | Tickets with severity, cloud, status and time against target |
| Evidence | A console showing simulated `kubectl`, `helm` and `aws` output |
| Diagnosis | The matched cause, its lines, and why other causes were ruled out |
| Fix | Options to apply: some work, some do not, some are refused |
| Reply and feedback | A drafted customer reply with a checklist, and a note to engineering |
| Timeline | What happened on the ticket, with shift times |
| Shift handoff | A summary of open, mitigated and resolved tickets |
| Engineering feedback | Relayed problems, counted with invented earlier tickets |
| How it works | The method and its trade-offs |

The tickets cover a wrong health check, a missing setting, a memory limit, a missing image,
a full node group, a locked release and a cloud permission error.

## Why it is built this way

- **A diagnosis lists its evidence.** Ten rules read the pods, events, logs and other readouts, and a match cites lines from the ticket's starting readouts. The limit: after a fix, those links can highlight other lines or nothing.
- **A wrong fix leaves the cluster broken.** A working fix changes a small description of the cluster, which is then drawn again. The limit: you choose from listed options, and their outcome text is written by hand.
- **Some options are refused.** Choosing one records the refusal and leaves the cluster as it was. The limit: each refused option is marked by hand, so no command is analyzed.
- **A reply is checked before it is marked sent.** It needs a cause, a change, a way to verify, a way to prevent, 50 to 200 words and none of a short list of dismissive words. The limit: these are word matches, so filler with the right phrases passes, and a later API call can replace a sent reply.

![The fix options after one has worked](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/kube-oncall-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> S[Python web server]
  S --> T[Visitor shift state in memory]
  Q[Ticket descriptions] --> T
  T --> C[Simulated cluster readouts]
  C --> E[Console]
  C --> R[Diagnosis rules]
  R --> D[Reply template and checklist]
```

A cluster is the group of machines that runs the customer's app.

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, standard library HTTP server |
| Page | One HTML file with its own script |
| Diagnosis | Rules in Python, no model |
| Storage | In memory, no database |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. The app has no packages to install and no keys.

```bash
cd projects/kube-oncall-desk
PYTHONPATH=src PORT=8080 python3 -m oncall.server
```

Then open port 8080. To run the tests:

```bash
cd projects/kube-oncall-desk
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
```

## Technical details

- **Privacy:** the browser makes an id, keeps it in local storage and sends it with its data requests. Someone who has the id can see that shift. Requests without a valid id share one shift.
- **State:** past 300 shifts, adding a new one drops the least recently used. A visitor's shift idle for over 6 hours is cleared on a later data or health request. A restart clears the lot.
- **Clock:** shift time is simulated. The first triage of a ticket adds 4 minutes, a working fix 5, a failed one 6 and a sent reply 3. Targets for first mitigation are 30, 60 and 240 minutes by severity.
- **Diagnosis timing:** it is worked out from the ticket's starting state, so running it after a fix still shows the original cause.
- **Sending:** the reply is only marked as sent. Nothing leaves the app.
- **Tests:** they cover the diagnoses, fixes, refusals, reply checks, console and web errors.
- **Not included:** a real cluster, cloud account, language model or ticket system.
