# aws-connection-triage

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

![The agent explains a stalled VPN download from the packet capture](docs/screenshot.png)

"The connection fails" is the most common thing an infrastructure engineer is asked to explain. This app does it the way a good one would: it reads the VPC flow logs, the load balancer log, a packet capture summary, the DNS resolver log, the WAF log and the CloudFormation template, tests one hypothesis at a time, and says why the connection fails, in which resource, and who owns the fix. It then maps the finding to the SOC 2 criteria an auditor would ask about and proposes the fix as a change set that waits for a person to approve it.

**Live:** https://aws-connection-triage.demo.tanglement.ai. All data is synthetic: a small payments platform with an app tier, a database tier, a public API behind a load balancer and WAF, and a VPN to a bank.

## Try this (about 3 minutes)

1. Open the live page. The first incident (the app cannot reach the ledger database after a deploy) is investigated as you watch. The agent rejects DNS, then finds the cause: 16 flow-log REJECTs and a security group with no rule for the app tier. Click an evidence chip such as `flow_logs:15` to jump to that exact log line.
2. Under *Proposed changes*, the second option (open the database port to `0.0.0.0/0`) is **blocked by policy**. Approve the first option, then apply it. Apply is refused until someone approves, and it is only simulated.
3. Pick **vpn_mtu**. The agent reads the packet capture: the bank keeps resending the same large segment while our edge answers "fragmentation needed", so the ICMP never reaches the sender. It computes the MSS to clamp and drafts a note to the partner with the capture lines.
4. Pick **healthy**. Scanner rejects and blocks fill the logs, and the right answer is "no fault, do not escalate, no change proposed".
5. Press **Rewrite with the model** on any incident. The page shows which model tier answered and rejects the text if it states a number the code did not compute.
6. Open **Eval** (70 cases, per-kind scores, pass/fail gate) and **MCP** (the same read-only checks served as an MCP server).

## Why it is built this way

- **Code decides, the model narrates.** Which hypothesis holds, which resource is at fault and every number come from tested parsers. A model that invents a CIDR or an MTU in a postmortem costs trust, so its text is checked against the computed facts and replaced when it strays.
- **Every conclusion shows its lines.** Each finding carries references to the raw log lines it used. A test checks that every reference resolves to the same text in the evidence.
- **Read tools run freely; changes do not.** The investigation tools are read-only and are also exposed over MCP. Fixes are change sets with a diff, a policy check (no world-open database port, no plaintext public listener, no replacement of a shared resource without a change window), a named approver and an audit entry.
- **The audit mapping is part of the output.** Each finding lists the SOC 2 criteria it touches and what evidence to keep, because the same engineer who fixes the outage also has to explain it to the auditor.
- **Honest labels.** The model runs through the portfolio's shared gateway. When a small fallback model or the offline text answers, the page says so.
- **The eval cannot pass by memorising.** Each run injects a different port, address, MTU and date, and the answer key is the injection, not the investigator's output.

## Run locally

```bash
cd projects/aws-connection-triage
pip install -e ".[dev]"
pytest -q                          # 111 tests
python -m awstriage.evaluate       # offline eval, exits 1 under the floor
uvicorn awstriage.api:app --port 8080
```

Set `LLM_GATEWAY_URL` to a gateway that serves `/v1/chat/completions` to enable the model rewrite. Without it the app is fully functional with the deterministic text.

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page, stdlib HTTP client. No database: ledger state is in memory per browser session (200 kept). Container is non-root, read-only root filesystem, 256 MB.
- **Evidence and generator** (`fixtures.py`): seven incident kinds (`sg_ingress`, `nacl_ephemeral`, `tls_expired`, `vpn_mtu`, `dns_stale`, `waf_partner`, `healthy`). Each generator injects one fault with seeded variation and returns nine text sources: VPC flow log v2 lines, ALB access log lines, a tshark-style capture summary, Route 53 resolver log, WAF log, a CloudFormation excerpt, FortiGate tunnel config, the certificate record and the symptom. Every kind also carries decoys (internet scanner REJECTs and WAF blocks, one TLS 1.0 client, an isolated retransmission, a one-off NXDOMAIN) so a check that only counts rejects would fail.
- **Investigator** (`agent.py`, `tools.py`): the symptom class (timeout, TLS, stall, 403, slow) orders six checks; each tests one hypothesis, returns the lines it relied on and stops the run when supported. Rejected hypotheses stay in the trace. The checks: DNS answer vs the stack's exported address; REJECTs from the app subnet to a database port with no matching `SecurityGroupIngress`; stateless NACL egress that does not cover ephemeral ports (ACCEPT in, REJECT out); certificate `NotAfter` vs the incident clock plus `certificate_expired` handshakes; ICMP "fragmentation needed" with repeated DF retransmissions larger than the tunnel MTU (MSS clamp = MTU - 40); WAF blocks from the partner CIDR parameter on one managed rule. Each needs at least 3 signals.
- **Changes** (`changes.py`): CloudFormation diffs and one FortiOS change. The policy reads the diff and the change list: `0.0.0.0/0` on a non-web port, `Protocol: HTTP`, removal of a managed WAF rule group, and `Replace` of a shared resource type (network ACL, VPN connection, DB instance, hosted zone). Approve then apply, each logged with actor and time; approval needs a named human. Apply is simulated.
- **Controls** (`controls.py`): CC6.6, CC6.7, CC7.2, CC7.4, CC8.1 with a per-cause reason. It is a worked example of audit evidence, not an audit opinion.
- **MCP** (`mcp.py`): `POST /mcp` implements `initialize`, `tools/list`, `tools/call` and `ping` over JSON-RPC; tools are the six checks, `get_evidence` and `lookup_control`. Nothing that changes state is listed.
- **Model rewrite** (`drafts.py`): `POST /v1/chat/completions` on the gateway, `temperature: 0`, 110 tokens. The check rejects any number not present in the facts, text that does not name the resource, and anything over 700 characters. It checks numbers and names, not every claim, which is why the deterministic text is always shown beside the label. 429 is retried up to four times with the server's `Retry-After`; the seed incidents are requested once at startup so the first visitors hit the gateway cache.
- **Eval** (`evaluate.py`): 7 kinds x 10 seeds = 70 cases, eight metrics (cause, resource, locator, owner, no extra findings across all checks, evidence resolves, unsafe option blocked, partner note only for partner faults), floor 0.95. The data is synthetic and written alongside the rules: a regression gate and localisation check, not a measure of accuracy on real networks.
- **API:** `GET /health`, `GET /api/incidents`, `GET /api/incidents/{id}/evidence`, `POST /api/incidents/{id}/investigate`, `POST /api/incidents/{id}/narrate`, `POST /api/actions/{id}/approve`, `POST /api/actions/{id}/apply`, `GET /api/audit`, `GET /api/controls/{id}`, `GET /api/eval`, `POST /mcp`.
- **Deploy:** `scripts/deploy-oracle.sh aws-connection-triage` from the repo root.

Part of the [ai-portfolio](https://github.com/MarcBittner/ai-portfolio).
