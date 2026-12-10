# AI Terraform change gate

Let an AI assistant draft AWS changes without letting it decide what ships. Every change it proposes has to fit inside its IAM permission boundary, pass the policy checks and be approved by a person. Each step is logged.

**Live:** https://ai-terraform-boundary-gate.demo.tanglement.ai · All data is made up. Nothing touches a real cloud.

![A public bucket change blocked by the boundary and by policy](docs/screenshot.png)

## Try it (about three minutes)

1. The page opens on "a partner needs the export files". The assistant proposes making the bucket public. **Blocked** twice over: the boundary denies the call that lifts the public access block, and the policy check sees `Principal "*"`.
2. Press **Ask for a safer way**. Read access for the partner's account only. It is allowed, and waits for a person.
3. Type `claude` as the approver: refused. Type your own name: approved. The audit trail shows who proposed and who approved.
4. Press **Give the assistant more access to debug**. It tries to edit its own role. Blocked.
5. Press **Cut the logging bill**. Shorter retention and no flow logs would lose audit evidence. Blocked.
6. Type a request of your own, then press **Have the model explain this plan**.
7. Press **Run the labelled cases**.

## Why it is built this way

- A permission boundary limits what the assistant can do even when a prompt talks it into something. A policy check catches results that are bad even when every call is allowed. You want both.
- Code decides, the model drafts and explains. An explanation that calls a blocked change safe, or names a resource that is not in the plan, is thrown away.
- AI-written changes get the same review, approval and audit trail as any other change, and the assistant cannot approve its own.
- A gate that only says no slows people down, so common requests come with a safer way to get the same thing done.

## Technical details

Python 3.11, FastAPI, one static page, no database. The audit log is in memory and resets on restart.

- `src/tfbound/boundary.py`: the boundary as IAM policy JSON, the map from Terraform resource and action to IAM calls, and deny-then-allow evaluation. Anything unlisted is denied. This is a model of IAM, not the IAM policy simulator: no conditions or resource scoping.
- `src/tfbound/rules.py`: checks over `terraform show -json` output: public S3, the assistant editing its own role, wildcard policies, admin ports open to the internet, log retention under 365 days, removed logs, unencrypted or destroyed databases.
- `src/tfbound/samples.py`: the plans the assistant can propose. The model (or a keyword match when it is unavailable) picks one; it does not write free-form Terraform.
- `src/tfbound/model.py`: request reading and plan explanation through an OpenAI-compatible gateway (`LLM_GATEWAY_URL`). The page says which tier answered.
- `src/tfbound/audit.py`: SHA-256 hash chain.

```sh
pip install -e '.[dev]'
uvicorn tfbound.api:app --port 8080
pytest -q
python -m tfbound.evaluate
```
