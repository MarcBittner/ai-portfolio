# agent-mistake-release-gate

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://agent-mistake-release-gate-demo.tanglement.dev

![main screen](docs/screenshot.png)

A support team at a crypto wallet uses an AI agent to answer tickets. Sometimes the agent is wrong: it tells a user to send money again while the first transfer is still on its way. This tool takes such a mistake, turns the staff member's note into a test case, finds the step that caused it, and only releases a fix that breaks nothing else. The tickets, transactions and rules are invented.

## Try it

1. Press **Reset sample data**. The first run, **Told to send twice**, is open. Press **Write the test case**. The step table gains a **Right answer** column, and the header reads *16 of 17 test cases right*.
2. Press **Find the step that broke**. **Look up the transaction** reads *Broke here*: the explorer timed out and the agent took that for "not found". **Apply the rules** gave the wrong answer too, but reads *Passed the mistake on*.
3. Under *Read an explorer timeout as "still pending"*, press **Run release check**. It reads **Blocked**: it fixes this ticket and breaks *Slow explorer, transfer never sent*. Press **Release** anyway and it is refused.
4. Under *Ask the explorer up to three times, then hand over to a person*, press **Run release check**, then **Release**. Version 13 goes live and tells the user to wait.
5. Press **Roll back to version 12**. The wrong answer is back, and the test case still catches it. The other five runs broke for other reasons and work the same way.

## Why it is built this way

- Each step is run again on its own with the right input. A step that is still wrong is at fault. A step that comes right was only handed a mistake. Reading the log from the end would blame the wrong step.
- A language model may write the test case, but code decides whether it counts. The values must be on a list, the quote must be in the note, the state must match the explorer's record, the action must match the written rules, and the live version must fail the case. If the model is down or its draft fails, plain keyword rules write the case, and the screen says which one did.
- A release needs a passing check against the same live version and the same number of test cases. If either has changed since, the server refuses and asks for a new check.
- Cases that already fail do not block a release, or the first open mistake would stop the fix for the second. Cases that are right today must stay right.

## Technical details

- Go 1.22, standard library only. One binary serves the JSON API and a plain HTML and JavaScript page.
- `agent.go` is the four-step agent, `draft.go` writes and checks test cases, `diagnose.go` finds the faulty step, `gate.go` compares two versions, `desk.go` holds releases and rollback.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. It is used for the test case only.
- Tests cover the cause of all six failures, two faults in one run, both fixes for each failure in every combination of earlier fixes, refused model drafts, a model that is down or slow, checks that went stale, and rollback. `go run . eval` runs the 16 starting cases and fails if one is wrong.
- Not included: a real agent, explorer or ticket system. The agent's reading step is keyword code standing in for a model, so every check gives the same result twice. The fixes are prepared, not written by the tool. There is no sign-in. State is in memory, shared by visitors, and resets on restart.

```sh
docker build -t agent-mistake-release-gate . && docker run -p 8080:8080 agent-mistake-release-gate
```
