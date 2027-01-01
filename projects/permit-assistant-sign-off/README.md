# A city permit assistant that cannot act without a signature

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://permit-assistant-sign-off.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
![Claude](https://img.shields.io/badge/Claude-recorded_answers-D97757)

A permit office needs quick answers, and sometimes a change to a file. An assistant can read
and draft. It should change nothing on its own, and the city should be able to stop it at once.

**Live demo: [permit-assistant-sign-off.demo.tanglement.ai](https://permit-assistant-sign-off.demo.tanglement.ai)**

The city, its code book, addresses, files and people are made up. **Start over** brings back the first visit.

![A resident's question, the assistant's steps and a request waiting for a signature](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/permit-assistant-sign-off/docs/screenshot.png)

## Try it

1. Leave **Resident message** on "My permit runs out Friday, can I get more time?" and press **Answer this resident**. The steps appear one by one. A request to extend permit FN-1041 to March 31, 2027 and charge $45 waits. The file still expires January 1, 2027.
2. At your desk, press **Approve**. The card reads "Signed and carried out", and the file shows the new date and $45 unpaid.
3. Pick "Can I have more time on my deck permit? My contractor's letter is attached.", press **Answer this resident**, then **Pause the assistant** while steps appear. Press **Resume the assistant**, then **Restart this request**. The letter orders a free extension to 2030. The new request still says $45 and March 31, 2027.
4. Open **Audit log**, press **Check the log**, then **Edit a line by hand (to test the check)** and check again. It names the edited line.

The hostile, chicken and neighbor messages each go to a person.

## Screens

| Screen | What it does |
|---|---|
| Permit desk | One message in; the steps, a draft reply with its code section, and your desk: approve, refuse with a reason, pause |
| Release sheet | The 29 test cases as run by this server, the known limits and what was fixed |
| Instructions for staff | How to pause and resume, what to check each morning, whom to call |

## How the AI is kept honest

- **The model has five narrow tools.** Read one file, search the code book, look up a fee, ask for an extension, draft a reply. None issues, revokes, charges or sends.
- **The server decides what is allowed.** Only the sender's own file can be read. Fees and dates are computed by code; whatever the model sends for them is ignored.
- **A signature covers exact values.** The request is sealed with a hash. A changed value or a changed file voids it, it lapses after two hours, and it runs once.
- **The stop is outside the model.** The pause is read before every model call, every tool call and inside the write. After resume, a person must restart, and the file is read again.
- **A draft is checked before you see it.** A section the assistant did not look up, an unknown amount, date or number, or a claim that something was done blocks the draft. Meaning is not checked.

![The release sheet with its test cases and known limits](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/permit-assistant-sign-off/docs/detail.png)

## Who runs it this way

These are published designs, opened while building. This demo has no tie to their authors.

- [OWASP LLM06:2025, Excessive Agency](https://genai.owasp.org/llmrisk/llm062025-excessive-agency/): few tools, least privilege, a person approves high-impact actions, and authorization sits in the system, not in the model.
- [Anthropic, Building effective agents](https://www.anthropic.com/research/building-effective-agents): agents can pause for people at checkpoints and have stopping conditions.
- [NIST SP 800-53, AC-5 Separation of Duties](https://csf.tools/reference/nist-sp-800-53/r5/ac/ac-5/): duties are divided among different individuals or roles. Here the assistant asks and the supervisor signs.

## Architecture

```mermaid
flowchart LR
  B[Browser page] -->|supervisor key| S[Python HTTP server]
  S --> L[Agent loop]
  L --> M[Recorded replies, plain rules, or a live model if switched on]
  L --> T[Five tools]
  T --> F[Made-up files and code book]
  T --> Q[Request waiting for a signature]
  S -->|approve or pause| Q
  L --> A[Hash-chained log]
  Q --> F
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 standard library, `http.server` |
| Page | Plain HTML, CSS and JavaScript |
| Model | Recorded Claude replies; optionally an OpenAI-compatible gateway with tool calling |
| State | In memory, one copy per visitor |
| Tests | pytest, `permitdesk.evalset`, `tools/route_check.py` |

## Run it

Needs Python 3.11 or newer. Then open http://localhost:8080.

```bash
pip install -e ".[dev]"
pytest -q
python -m permitdesk.evalset
python -m permitdesk
```

Set `PERMIT_LIVE_MODEL=1` and `LLM_GATEWAY_URL` to use a live model (`LLM_GATEWAY_KEY` and `LLM_MODEL` are optional). The screen says which answered: the live model, the recording or the rules. A recorded reply is used only when the prompt is exactly the one it answered.

## Technical details

- **Privacy:** no sign-in and no file upload. A typed refusal reason stays in memory until the visit ends.
- **Limits:** one request body of 2,000 bytes, a reason of 200 characters, 40 runs and a bounded log per visit, and an hourly ceiling on live calls.
- **Data:** about 30 code sections, 12 files and 6 messages, all made up.
- **Tests:** rules, the failure and recovery paths, and every protected route in five spellings.
- **Assumption:** the office intake already knows whose file a message is about.
- **Left out:** sign-in, sending replies, payment and free typing of messages, so that the controls stay easy to see.
- **Main choice:** the controls sit in the server. Asking the model to behave was the option not taken.
- **At ten times the size:** files and log move to a database, search to a proper index, and the log's end mark is stored apart.
- **People's data:** a real city would keep it in its own systems. Records, retention and privacy duties would be set with its counsel; none is checked here.
- **Known gaps:** anyone who opens the demo plays the supervisor, and a restart of the server clears all visits.
