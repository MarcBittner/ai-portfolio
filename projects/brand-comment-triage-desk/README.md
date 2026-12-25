# Brand comment triage desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://brand-comment-triage-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)

Comments arrive on a brand's social posts faster than a small team can answer them. For one
comment at a time, this app says what kind it is, picks an action and, where one is due, drafts a reply.
Code checks the proposal before a person can approve it.

**Live demo: [brand-comment-triage-desk.demo.tanglement.ai](https://brand-comment-triage-desk.demo.tanglement.ai)**

All brands, customers and comments are invented. Nothing is posted anywhere.

![A complaint that a keyword rule had hidden, with what the checks find](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/brand-comment-triage-desk/docs/main.webp)

## Try it

1. Press **Complaint hidden by the keyword filter**. The desk says hiding it is wrong and that it has waited past the 60 minute target.
2. Press **Use the rule planner**. You see the proposal, each check, and the figures before and after.
3. Press **Approve**. The approved record shows the action, the reply, the support handoff and whether the response was within target.
4. Press **Try a risky change by hand**. It calls the complaint spam and hides it. The result is blocked, and pressing **Approve** on it is refused.
5. Press **Allergic reaction answered by the auto-reply bot**, then **Ask the model**. The label says whether a model or the rule planner answered, and any failed check is shown in red.

## What it does

| Part | What it does |
|---|---|
| Pick a case | Five prepared comments, plus fields you can edit: brand, comment, minutes waiting, and the action the keyword rules chose |
| What the checks find | Detected class, right action, response target and what is wrong |
| Proposed change | From the model, the rule planner or a hand-made risky change, with each check |
| Approved output | The approved record and the latest entries of the audit log |
| Evaluation (offline paths) | Scores the analysis, the reply checks and the rule planner, without a model |

## How the AI is kept honest

- **Code decides what kind of comment it is.** Text patterns set the class, and a proposal with another class is blocked. The limit: the patterns are a short word list. "It gave me hives" is read as unknown, and "trash" as a safety report because it contains "rash".
- **A complaint cannot be hidden when it is read as a complaint.** It may only be answered or sent to support. The limit: an angry one that calls people idiots is read as abuse, and one with an http link as spam, and both may be hidden.
- **A recognised safety report goes to the crisis team.** No other action passes, and a public reply fails a check. The limit: a report in words the patterns do not know is not recognised.
- **Replies are checked for forbidden content.** The checks look for links and handles, refund or discount promises, stock or shipping claims, numbers not in the comment and a missing brand name. The limit: they match phrases and separate digit runs. "bit.ly/go" passes the link check, and "money back" passes the promise check.
- **A blocked proposal cannot be approved.** The server refuses it. The limit: a passed check means the patterns found nothing, so a person still has to read the reply.

![A model proposal blocked, with the failed check shown](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/brand-comment-triage-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> K[Class patterns and policy]
  A -->|optional| G[Model gateway]
  G --> C[Checks in code]
  K --> C
  C -->|passed| P[Person approves]
  P --> L[(Audit list in memory)]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn, Pydantic |
| Page | One static HTML file |
| Model | Optional, behind a chat completions gateway |
| Tests | pytest |

## Run it

Needs Python 3.11 or later.

```bash
cd projects/brand-comment-triage-desk
pip install -e ".[dev]"
pytest -q
python -m commenttriage.evaluate
uvicorn commenttriage.api:app --port 8000
```

Then open http://localhost:8000. Set `LLM_GATEWAY_URL` before the last line to have
**Ask the model** call a model. Without it the rule planner answers and the page says so.

## Technical details

- **Retry:** if the model's text holds no usable proposal, or the proposal is blocked, it is asked once more. A second unusable one gives way to the rule planner; a second blocked one is shown as blocked. A gateway reply of an unexpected shape can fail the request.
- **Response targets:** safety 15 minutes, abuse and spam 30, complaint 60, purchase question 120, unknown 240, praise 1440. The waiting time is the number in the field, not a clock.
- **Reply rules:** a reply action needs 20 to 280 characters. The content checks run whenever a reply text is present.
- **Model:** the request carries no key and no model name, so the gateway must supply both. An answer from the gateway's offline tier counts as none.
- **Privacy:** **Ask the model** sends the gateway the comment, the brand name and the visitor's address.
- **State:** the last 200 proposals and 50 approvals are kept in memory and lost on restart. There is no sign-in.
- **Eval:** the cases were written for these rules, so a full pass is not accuracy on real comments. It exits 1 on a failure.
- **Not included:** any connection to a social network, posting, support tickets or paging.
