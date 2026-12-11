# Brand comment triage desk

Comments pour in on a brand's social posts faster than a team can read them. For each comment this desk works out what it is (spam, abuse, a complaint, a purchase question, praise or a safety report), picks the action (hide, reply, escalate to support, page the crisis team, like) and drafts the public reply. A model proposes; code checks the class, the action and every word of the reply; a social marketer approves. It also tracks how long each comment waited against a first-response target. Brands and comments are invented.

Live: https://brand-comment-triage-desk.demo.tanglement.ai

## Try it (about three minutes)

1. Click **Complaint hidden by the keyword filter**. The keyword rule hid an angry customer's late-order comment. The desk says why that is wrong and that it is past the 60-minute response target.
2. Click **Ask the model**. The label names the model and tier that answered. Its class, action and reply are checked; a reply that promises a refund, invents a number, adds a link, states stock or shipping facts it cannot know, or is not signed by the brand is blocked with the reason and retried once. If no model answers, the rule planner does and says so.
3. Click **Use the rule planner**, then **Approve**: the approved record shows the action, the public reply, the support handoff and whether the response landed within target.
4. Open **Allergic reaction answered by the auto-reply bot**: a health report can only go to the crisis team, never to a public auto-reply.
5. Open **Stock question nobody answered**, **Spam link left up** and **Happy customer** for the reply, hide and correct cases.
6. Click **Try a risky change by hand** (calls a complaint spam and hides it): refused. Click **Run evaluation** for per-class scores.

## Why it is built this way

- **The model writes, code decides what ships.** A small model is good at a friendly reply and bad at policy. Every proposal is checked against rules a marketer can read: which actions each kind of comment allows, and what a public reply may never say.
- **Safe by default.** Complaints are never hidden, safety reports never get a public auto-reply, and a blocked proposal cannot be approved.
- **Measured.** Each approved action records the minutes waited and the target, so response time per brand can be tracked. The evaluation scores each class separately and exits non-zero on a regression, so it can gate a change.

## Run it

```bash
pip install -e ".[dev]"
uvicorn commenttriage.api:app --reload          # http://127.0.0.1:8000
LLM_GATEWAY_URL=http://localhost:8080 uvicorn commenttriage.api:app   # with a model
python -m commenttriage.evaluate                # per-class scores, exit 1 on regression
pytest -q
```

## Why this fits a staff product engineer on an AI social engagement platform

The role is about taking a rough idea (moderate and answer comments at scale with AI) to a shipped, measured feature without a trail of bugs. This demo is that loop in small: a clear first screen in the marketer's words, an AI step whose output is checked before a customer could see it, an approval step, a response-time measure, and an evaluation that blocks a regression.

## Technical details

- Python 3.11, FastAPI, one static page, no build step. State is in memory (last 200 proposals, last 50 approvals).
- `domain.py` holds the policy: class detection, allowed actions, response targets, reply checks and the evaluation cases. `kit.py` calls the shared LLM gateway (OpenAI-style chat endpoint), parses the JSON answer, validates it and retries once with the failure reasons.
- Derived from `mailroom-triage-router`, which uses the same propose, check, approve loop for scanned business mail.
