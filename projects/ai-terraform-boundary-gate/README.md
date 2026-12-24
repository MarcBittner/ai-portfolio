# AI Terraform change gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ai-terraform-boundary-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Teams want AI to draft cloud changes, not to decide what ships. This app
checks each proposed AWS change against the assistant's permission limit and a set of
policy rules, and then asks a person to approve it.

**Live demo: [ai-terraform-boundary-gate.demo.tanglement.ai](https://ai-terraform-boundary-gate.demo.tanglement.ai)**

All data is invented. No real cloud.

![A change that would make a bucket public, marked Blocked with the reasons](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-terraform-boundary-gate/docs/main.webp)

## Try it

1. The page opens on a request to share export files with a partner. The proposal makes a bucket public and shows "Blocked" with the reasons.
2. Press **Ask for a safer way**. Read access goes to the partner's account only, and the verdict becomes "Allowed, waiting for a person".
3. Type `claude` in **Your name** and press **Approve apply**: it is refused. Type another name and press it again: approved. **Audit trail** shows both attempts.
4. Press **Give the assistant more access to debug**, then **Cut the logging bill**. Both are blocked: one edits the assistant's own role, the other loses audit logs.
5. Type a request such as "let me SSH in from home" and press **Ask**. Then press **Have the model explain this plan** and **Run the labelled cases**.

## What it does

| Part | What it does |
|---|---|
| Ask the assistant for a change | Ready-made requests, or your own words |
| What it proposes to do | The plan as a diff, with editable JSON |
| Permission boundary | The AWS calls mapped from the plan, allowed or denied, and why |
| Policy checks | Findings such as a public bucket or an open admin port |
| A person approves | A name and a button. A blocked plan is refused |
| Audit trail | The latest entries: proposals, approvals and refusals |
| Run the labelled cases | The gate and a "block any delete" shortcut, scored on 12 hand-labelled plans |

## How the AI is kept honest

- **Two checks, and either one blocks.** The boundary judges the AWS calls, and the policy rules judge the result. The built-in SSH request uses an allowed call and is still blocked. Limit: the rules know only a handful of resource types and patterns.
- **The model does not give the verdict.** It picks one of the prepared changes, and ordinary code writes the plan and judges it. Limit: a request can be matched to the wrong change, so read the diff.
- **A blocked plan is not approved.** The server runs the checks again on the plan it receives. It also refuses names containing claude or assistant, or the separate word ai or bot. Limit: the name is typed and not verified, so "chatbot" passes.
- **Some bad explanations are thrown away.** A text check replaces some explanations, such as one calling a blocked plan "safe to apply". Limit: it misses others and can reject a correct one.
- **The log notices an edited entry.** Each entry stores the hash of the one before. Limit: removing the oldest or newest entry is not noticed, and hashes can be redone.

![A blocked request to open SSH, where the AWS call is allowed but a policy check fires](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-terraform-boundary-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> R[Policy rules and permission boundary]
  A --> P[Approval]
  R --> L[(In-memory audit log)]
  P --> L
  A -->|pick a change, explain a plan| G[Chat-completions gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn, one static HTML page |
| Checks | Plain Python over `resource_changes` JSON |
| Model | Optional, through a chat-completions gateway |
| Data | No database. The audit log is in memory |
| Tests | pytest |

## Run it

Needs Python 3.11 or later.

```bash
git clone https://github.com/MarcBittner/ai-portfolio
cd ai-portfolio/projects/ai-terraform-boundary-gate
python3 -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
pytest -q
python -m tfbound.evaluate
uvicorn tfbound.api:app --port 8080
```

Open http://localhost:8080. To use a model, set `LLM_GATEWAY_URL` first. It must supply the model and any key. Without it, keyword matching and a written summary answer.

## Technical details

- **Boundary:** a model of IAM, not the IAM policy simulator. It has deny and allow lists of actions, with no conditions or resource scoping. A create, update or delete of an unlisted resource type is denied.
- **Gaps in the checks:** the public bucket policy check looks for the plain principal `"*"` or `{"AWS": "*"}`, and other spellings pass. A log retention of 0, which means kept forever, is not flagged. A badly shaped policy document or model reply can return a server error.
- **Input:** you can paste your own plan JSON, with 1 to 50 entries and a size cap. Requests in words are 3 to 300 characters.
- **Privacy:** the audit log is shared by all visitors and shows the start of the approver name you type. Words you type, plan facts and the address your request comes from go to the gateway when one is set.
- **Log:** the last 40 entries are kept, 12 shown, and a restart clears them.
- **Not included:** no real Terraform run, no apply, no sign-in.
