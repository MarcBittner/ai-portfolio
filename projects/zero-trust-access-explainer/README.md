# zero-trust-access-explainer

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

![evaluation screen](docs/screenshot.png)

A design assistant for replacing a flat VPN with per-resource, identity- and device-checked access. Give it a customer's users, devices, applications and a month of observed VPN sessions. It writes a rollout policy, checks that policy against what people actually use, finds out why a pilot does not work, and says early whether the evaluation should go ahead. A language model then explains the result to a security lead, an executive or an operations lead; it never decides anything.

**Live:** https://zero-trust-access-explainer.demo.tanglement.ai. All customers are invented.

## Try it in three minutes

1. Press **1. Clean customer**. The page shows the success criteria that were agreed before any work, the simulated impact (user-to-resource pairs that can connect fall from 344 to 123), risks with the rows they came from, and the generated policy next to the validator's checks. All pass, so the policy is marked ready.
2. Press **2. Broken integration**. The pilot connector at the data centre cannot open the clinical apps. The policy is *not* marked ready. The diagnosis groups three failures into one cause (the connector's resolver has no forwarder for the internal zone), quotes the failed lookups, and proposes the fix. Press **Apply this fix in the simulation and re-run**: the probes pass and the policy turns ready.
3. Press **3. A deal-breaker**. Fourteen shared kiosks cannot run a client and the warehouse scanners find each other by multicast. Both were written down as deal-breakers, so the answer is *disqualify early*, with the reason.
4. Choose an audience and press **Explain**. The text is labelled with the model tier that wrote it. Open **Eval** for twelve labelled scenarios.

## Why it is built this way

- Code decides, the model narrates. Who can reach what, whether a policy is ready, what is broken and what the verdict is all come from tested functions. The model only phrases computed facts, and its reply is shown only if every number in it appears in those facts. Otherwise a template is shown and the label says so.
- The policy is only called ready when the validator passes on the text you can see *and* every agreed criterion is met. The validator re-reads the document, not the object that produced it.
- A evaluation can end in "no". Criteria are written first, some are marked as deal-breakers, and an unmet deal-breaker produces an early disqualification instead of a longer pilot.
- Every risk names the rows it came from (log lines, device inventory, site inventory).
- The demo runs with no model at all. The eval and the tests never call one.

## Run it

```bash
cd projects/zero-trust-access-explainer
pip install -e ".[dev]"
uvicorn ztaccess.api:app --port 8040      # open http://127.0.0.1:8040
pytest -q
python -m ztaccess.evaluate               # rewrites eval-report.md, exit 1 if the gate fails
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway to get model explanations.

## Technical details

- **Data** (`data.py`). Three synthetic customers with a directory (users in one group each, one device each with encryption, endpoint protection and patch state), resources (address, protocol, ports, connector site, sensitivity, owner groups), the group names the identity provider sync delivered, a probe per resource run from its connector (DNS and TCP result with the raw detail line), and 30 days of observed sessions on the old VPN.
- **Policy** (`engine.generate`). Deny by default; one policy per resource granting its owner groups, requiring MFA, and for high-sensitivity resources a compliant device (encrypted, protected, patched). The artefact is JSON text.
- **Validator** (`engine.validate`). Schema, default deny, references resolve against the directory, every resource covered, device posture on sensitive resources, no wildcard grants, and a replay of every observed session through the policy (needs 98% preserved). Blocked sessions are reported with a reason: no policy, or failed posture.
- **Impact** (`engine.impact`). User-to-resource pairs that can connect today (a flat VPN reaches all of them) versus under the policy, per resource.
- **Diagnosis** (`engine.diagnose`). Eight causes: `dns_unresolvable` (grouped per connector site), `port_blocked` (SYN dropped), `service_not_listening` (RST), `idp_group_mismatch`, `protocol_unsupported` (multicast, ICMP), `agentless_clients`, `posture_signal_missing`, `access_drift`. Each has evidence text and a fix proposal; fixes that can be simulated (`dns:`, `fw:`, `idp:`) are re-applied to the inventory and the whole plan is re-run.
- **Decision** (`engine.decide`). Six criteria. Unmet deal-breaker: disqualify early. Unmet other criterion: proceed after a fix. All met: proceed.
- **Model path** (`llm.py`). One call per explanation to `{LLM_GATEWAY_URL}/v1/chat/completions`, `max_tokens` 90, the visitor id forwarded; the tier and label are shown. The guided inputs are identical every time, so they are served from the gateway cache. A gateway error, an offline tier or an ungrounded reply falls back to the template.
- **Eval** (`evaluate.py`, report in `eval-report.md`). Twelve scenarios: a customer plus faults injected by hand, expected causes, verdict and ready/blocked written before running. Reports exact cause match, verdict and ready accuracy, and precision and recall per cause. The gate needs 100% on verdict and ready and 90% on causes. The faults are injected by the author, so this checks the logic on known cases, not coverage of real customers.
- **Limits.** The inventory is data, not a live connection; no packet captures are parsed (the probe detail lines stand in for them); the policy format is generic and would need a translator for a specific product; the small CPU model can phrase things loosely, which is why its label is always shown.
- **Hosting.** One container, 192 MB, no database, state rebuilt on start. Python 3.11, FastAPI, a single static page.
