# Windows fleet rehydrate desk

Moving a Windows platform to AWS is the easy half. The other half is being able to rebuild any server from a
known image, keep it inside guardrails, and find out quickly why something is slower than it was before. This
demo walks that half on made-up data. Live: https://windows-fleet-rehydrate-desk.demo.tanglement.ai

## Try it (about three minutes)

1. **Read and build.** A workload is already described in plain words. The model reads it, code checks every
   value, and you get a CloudFormation template, a Jenkins rebuild job and an account-level guardrail policy.
2. **Check a hand-built template.** Load the sample and press Check: eight problems, each with its fix.
3. **Rehearse a rebuild.** Run the canary on the patched image and approve it. Then pick the image captured
   without sysprep: the rebuild is blocked and approval stays off.
4. **Troubleshoot.** The slow overnight batch is settled by rules. The ticket about old server names is one no
   rule matches, so the model proposes a cause and must point at the line it used. The vague ticket gets no answer.
5. **Run the eval.** Fixed cases with expected answers, and a pass or fail gate.

## Why it is built this way

- The model only reads language. It cannot invent capacity (a number must appear in your text), it cannot pick
  an instance size outside the list, and it cannot pass a guardrail or a canary.
- Running servers are never patched in place. Patching is scanned and reported; fixes arrive as a new image and a
  rolling replacement, so every server is one that has been rebuilt before.
- Administration is through Session Manager. No inbound RDP, WinRM or SMB, and no key pairs.
- When the evidence is thin the desk says so and lists what to collect.

Nothing here touches an AWS account. The canary and rolling replacement are a rehearsal with scripted results;
the generated template is validated with cfn-lint but has not been deployed.

## Technical details

Python 3.11, FastAPI, one static page, no database.

| Module | Job |
| --- | --- |
| `spec.py` | bounded fleet specification and the keyword reader |
| `intake.py` | keywords first, model fills the gaps, code validates |
| `cfn.py` | CloudFormation (launch template, Auto Scaling group with `cfn-signal` and rolling update, internal ALB, SSM patch window, CloudWatch agent, alarms, dashboard), SCP, Jenkinsfile, PowerShell user data |
| `guard.py` | rules G1-G8 over CloudFormation JSON |
| `rollout.py` | canary gate and approval |
| `diagnose.py` | evidence ids, cause rules, validation of model proposals |
| `llm.py` | two calls to a shared OpenAI-compatible gateway (`LLM_GATEWAY_URL`); the page shows which tier answered |

The generated Jenkins job calls a `canary.py` that a real estate would supply with its own health checks.

```
pip install -e .[dev]
pytest -q                       # includes cfn-lint on the generated template
python -m rehydrate.evaluate    # exits non-zero if the gate fails
PYTHONPATH=src uvicorn rehydrate.api:app --port 8080
```

Without `LLM_GATEWAY_URL` the keyword reader and the rules run alone.
