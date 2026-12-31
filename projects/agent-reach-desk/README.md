# Agent reach desk

AI agents and integrations get their own sign-ins and permissions, often more than they need. This app
shows what each agent can reach, lets you remove permissions and add controls, replays its normal jobs
and hidden-instruction attacks against the result, and writes an access change record once a second
person approves.

The agents, people and requests are invented. Nothing is connected to a real system, no model is
called, and the replay follows written rules.

**Live demo: [agent-reach-desk.demo.tanglement.ai](https://agent-reach-desk.demo.tanglement.ai)**

## Try it

1. Press **Remove what sat unused 30 days**. One normal job stops working and one attack still runs.
2. Untick `s3:DeleteObject on driver-files/*` and tick **Sends and deletes wait for a person**.
3. Choose an approver who is not the owner, press **Approve change**, and download the record.

## How it works

- `records.py` holds three made-up agents: an AWS role, an Entra ID app registration and a vendor token.
- `core.py` holds the rules: idle and wildcard permissions, missing owner, old secrets, and the mix of
  outside text, sensitive data and a way to send it out.
- The server keeps nothing; each request carries the change under review.
- Limits: there is no connector to AWS or Entra ID, the policy shown is a sketch and not ready to
  deploy, and a held action is only as safe as the person reading it.

## Run

```
pip install -e '.[dev]'
pytest
uvicorn reachdesk.api:app --app-dir src --port 8080
```
