# network-config-review-agent

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

![review screen](docs/screenshot.png)

A reviewer for the networking setup of one Kubernetes node: its routes, its iptables rules and its conntrack settings. It sends test packets through the rules the way the kernel would, finds what is broken or risky, proposes a change with a rollback plan, and waits for a person to approve it. A language model explains each finding in plain words; it never decides whether something is a problem.

**Live:** https://network-config-review-agent.demo.tanglement.ai. All data is synthetic.

## Try it in three minutes

1. The page opens on **DNS blocked**. A hardening change set forwarding to default-deny and nothing allows pods to reach the cluster DNS pod. Two of eight must-hold flows fail. The finding comes with a short model explanation and a label that says which model wrote it, and with links to the exact lines of the snapshot that prove it.
2. Open the **recommendation**. You get the two rules to add, a re-run of all eight flows on the changed snapshot (8 of 8 hold), and a rollback plan: snapshot, a watchdog that reverts after 300 seconds, probes, and the inverse commands.
3. Type a name, press **Approve**, then **Apply (simulated)**. The finding disappears and the Audit tab shows two hash-chained entries. Apply before Approve is refused.
4. Press **Isolation hole**. A debug rule above the tenant-isolation jump makes the DROP rules below it dead code, so tenant A can reach tenant B's database. The fix moves one rule and is checked before it is offered.
5. Press **Healthy node**: the agent proposes nothing. Under **More scenarios**, *Conntrack alert at 74%* is also a no-action case, and *Two problems on a 2 GB node* shows a fix that is blocked because the bigger conntrack table would cost 380 MB against a 102 MB budget.
6. Open **Trace a packet** (or click any flow row) to see one packet go through nat PREROUTING, routing, filter and nat POSTROUTING, rule by rule. **Eval** shows root-cause results over ten seeded snapshots.

## Why it is built this way

- Code decides, the model narrates. Packet paths, verdicts, thresholds and patches are plain tested functions. The model only phrases facts the code computed, and its reply is shown only if every number in it appears in those facts. Otherwise a template is shown and the label says so.
- A change is only offered if it checks out. The patched snapshot is re-simulated: the finding must disappear, no new finding may appear, and no flow that works today may break. A change that fails this, or costs too much kernel memory, is blocked and cannot be approved.
- Every finding points at evidence: the line numbers that caused it, resolvable in the snapshot viewer.
- Every change ships with the way back out, generated with it, not written afterwards.
- The demo runs with no model at all. The eval and the tests never call one.

## Run it

```bash
cd projects/network-config-review-agent
pip install -e ".[dev]"
uvicorn netreview.api:app --port 8030      # open http://127.0.0.1:8030
pytest -q
python -m netreview.evaluate               # rewrites eval-report.md, exit 1 below the floors
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway to get model explanations.

## Technical details

- **Input.** A text snapshot with four sections: `### node` (memory, pod and service ranges, node addresses, uplink), `### ip route`, `### sysctl` (conntrack max and count) and `### iptables-save` (filter and nat tables). The parser reads the real `iptables-save` syntax: `-s`, `-d`, `-p`, `--dport` (ranges), `-i`, `-o`, negation, `-m conntrack --ctstate`, comments, `DNAT --to-destination`, `SNAT`, `MASQUERADE`, `RETURN`, user chains and jumps. Anything else is a 422 with the line number.
- **Simulator** (`netfilter.py`). nat PREROUTING (service and ingress DNAT), routing by longest prefix (blackhole routes included), filter INPUT or FORWARD on the translated address and port, nat POSTROUTING. The packet is the first of a flow, so ESTABLISHED rules do not match. Chain policy applies when no rule decides; every step is recorded with its line number.
- **Flows that must hold.** Eight fixed flows: DNS over UDP and TCP, a service VIP, egress to the internet (which must also be source-NATed), ingress through a node port, and three that must be denied (tenant A to B, B to A, internet to a database pod).
- **Rules** (`checks.py`): `NET-SHADOW-001` a DROP rule whose own traffic is decided first by an ACCEPT (found by sending each DROP rule a packet it is written to match), `NET-ISO-001` a must-deny flow is delivered, `NET-DNS-001` DNS not allowed under default-deny, `NET-FLOW-001` another must-allow flow is dropped, `NET-ROUTE-001` a blackhole route overlapping the pod or service range, `NET-SNAT-001` egress without source NAT (the near-miss rule is found and its interface corrected), `NET-CT-001` conntrack at or above 80%. Priority is a severity weight plus 5 per affected flow.
- **Fixes and gating.** Edits (insert, delete, replace) are applied to the snapshot text and the whole review is re-run. The conntrack table is resized so that current use is 40% of it (rounded up to 65,536) at 320 bytes per entry; growth above 5% of node memory is blocked.
- **Rollback plan.** Snapshot commands, an auto-revert `systemd-run` timer with the inverse commands, the apply commands (`iptables -I/-A/-D/-R` with positions, `ip route`, `sysctl -w`), probes derived from the affected and must-deny flows, then disarm. The plan is text: this demo changes nothing on a host.
- **Model path.** One call per finding to `{LLM_GATEWAY_URL}/v1/chat/completions`, `max_tokens` 60, visitor id forwarded; the tier and label are shown. On a gateway error, an offline tier or an ungrounded reply the template is used.
- **Session state** is in memory (200 sessions, least recently used evicted), the audit log is a SHA-256 chain per session, uploads are capped at 200 KB, and the UI renders all text with `textContent`.
- **Eval** (`evaluate.py`, report in `eval-report.md`): ten snapshots, seven rules (every rule appears in at least one key), two no-action controls, one mixed hold-out. Precision, recall and F1 per rule; fix re-verification; gating against the expected blocked set; evidence lines checked against the snapshot text. The tests also break a threshold and an answer key on purpose to prove the eval fails.
- **Limits.** It reviews a snapshot, not a live host: no ipsets, nftables syntax, IPv6, `mangle` or `raw` tables, kube-proxy IPVS mode, or conntrack zones. The DNS fix opens exactly the flow that failed, not a general policy. Python was chosen because the model path and the tests live there; the simulator is small enough to port.
