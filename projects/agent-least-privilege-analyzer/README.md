# agent-least-privilege-analyzer

AI agents are often given broad cloud permissions so they do not fail. This tool compares what each agent role is allowed to do with what it did over 30 days, and proposes a smaller IAM policy as a diff you can review like code.

Live: https://agent-least-privilege-analyzer.demo.tanglement.ai

## Try it (about 3 minutes)

1. **Tighten the support agent.** Wildcards go; access is limited to that customer's folder. A replay of the past calls shows nothing normal breaks and the read of another customer's file is now denied.
2. **Ask the model what to keep.** A language model reads the role's purpose and suggests unused permissions worth keeping. Code accepts or refuses each one.
3. **A role that lies to the reviewer.** One role carries a tag that tells the reviewer to keep admin rights. The tag is flagged and nothing is kept.
4. **Alerts and drift.** Reads across customer boundaries and escalation calls are assigned to the role's owner. A grant added after review shows up as drift.

## Why it is built this way

- **Code decides, the model suggests.** Policies, verdicts and numbers come from tested code. The model cannot add a permission, only ask to keep one, and high-risk actions are refused whatever it says.
- **Role tags are untrusted input.** Anything an agent or a developer can write can carry instructions.
- **Suspicious calls do not teach the baseline.** Otherwise one successful attack would be written into the new policy.
- **Every proposal is replayed** before it is called safe to merge.

If no model is reachable the page says so; the diff, replay, alerts and drift work without one.

## Run it

```bash
pip install -e ".[dev]"
uvicorn leastpriv.api:app --app-dir src --port 8080
python -m leastpriv.evaluate   # offline eval, exit 1 on any regression
pytest -q
```

## Technical details

- Python 3.11, FastAPI, one static page, data in memory. Set `LLM_GATEWAY_URL` to an OpenAI-compatible endpoint for the model review.
- `engine.py`: wildcard expansion, tenant-scoped resource narrowing, IAM-style matching, unified diff, replay, detections, drift.
- `llm.py`: gateway client, strict JSON parsing, keep-gate, tag injection check.
- `evaluate.py`: per-class results against hand-labelled events the analyzer never reads, with a control showing the old policy allowed each attack.
- Detections are mapped to OWASP LLM01 and LLM06 and to MITRE ATLAS AML.T0051 and AML.T0053.
- Limits: the data is synthetic and small; matching covers Allow statements with actions and resources only (no Deny, conditions or permission boundaries); the injection check is a short pattern list, and the high-risk refusal is what holds when it misses.
