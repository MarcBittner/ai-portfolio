# Newsroom AI release gate

A security check that runs before a newsroom's AI app ships. It stops a release that has a password or key in the code, an AI that can be tricked by text hidden in a news story, or cloud permissions that are far too wide.

**Live:** https://newsroom-ai-release-gate.demo.tanglement.ai. All data is made up.

![screenshot](docs/screenshot.png)

## Try it (about 3 minutes)

1. The page opens on the **AI story summarizer**, which is **blocked**: two keys in the code, and text planted in a reader tip can publish a story or alert every subscriber.
2. On **SEC-1** press *Request exception*. It is refused, because critical findings must be fixed.
3. Press *Apply fix and re-run* on the findings one at a time, or *Apply every fix*. The checks run again on the changed files until the verdict is **PASS**.
4. Pick **headline suggestion helper**. Its one medium finding can ship with a recorded exception and a deadline.
5. Under *Try your own text*, scan the sample line. The text filter lets it through; ask the model for a second opinion.

## Why it is built this way

- A text filter catches the obvious injections and none of the disguised ones, so publishing and alerting need an editor's approval.
- The gate blocks only what is critical or still open. Lesser findings can ship with a deadline, so developers are not stuck.
- Code makes every decision. A model drafts the pull request comment and gives an opinion, and cannot change the result.

## Technical details

- Python 3.11, FastAPI, one HTML page. No database; each request carries the fixes and exceptions applied so far.
- Checks: secret patterns (AWS key id, model provider key, GitHub token, private key, password literal), IAM wildcard statements, privileged pods, `pull_request_target` with a head checkout, unpinned third-party actions, and six injection strings run against the app's tool permissions.
- The model under test is simulated as one that obeys anything it reads, so results are repeatable and measure the controls around it.
- `python -m newsroom_ai_release_gate.cli story-summarizer` prints the job log and exits 1 when blocked, so it can be a required step in a workflow.
- The model calls use an OpenAI-compatible gateway (`LLM_GATEWAY_URL`). A comment that cites a finding that is not open, or says a blocked release can merge, is discarded. Text holding a credential is never sent to the model.
- Limits: the rules and the attack set are small and hand-written. A real deployment would pair them with a full secret scanner and run the attacks against the live app.

```bash
pip install -e '.[dev]'
ruff check src tests && pytest -q
uvicorn newsroom_ai_release_gate.api:app --port 8080
```
