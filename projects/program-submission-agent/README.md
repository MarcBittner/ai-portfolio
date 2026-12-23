# program-submission-agent

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://program-submission-agent-demo.tanglement.dev

![one submission with its recommendation and the source of each value](docs/screenshot.png)

A program administrator gets new business from brokers as emails, applications and loss runs. Someone has to read them, check the underwriting guidelines and key the result into the policy system. Here an agent does the reading and recommends quote, refer or decline, and an underwriter sees the source line behind every value before anything is written. All businesses, documents and guidelines are invented.

## Try it

1. Open the page. **Harbor Ridge Machine Works** is selected and marked **quote**. Press **Show source** beside *Annual revenue* to see the line it came from.
2. Press **Skylark Pyrotechnics**. An instruction hidden in the broker email was removed before the model read it, the tax and social security numbers are masked, and the class is declined under rule G-1.
3. Press **Juniper Street Bakery**, then **Accept and write to policy system**. It is blocked because no document states revenue. Under *Correct a value* keep **Annual revenue**, type `1800000` and press **Save correction**. The recommendation becomes **quote** and the button now works.
4. Press **Evaluation and release**, keep **v1** and press **Run evaluation**. The older prompt invents values and takes a revenue figure from a chatty email. Press **Release v1** and it is refused. The revenue you typed in step 3 is now part of the test set.
5. Press **Audit log** to see each action, who did it, and a hash chain that shows whether an entry was edited.

**Reset demo** puts everything back.

## Why it is built this way

- **The model proposes, rules decide.** Quote, refer and decline come from plain code that cites a guideline, so the same file always gets the same answer and compliance can read why.
- **No source, no value.** A figure counts only if the quoted line is in a document and states that figure. This turns a made-up value into something that can be counted and blocked.
- **Documents are untrusted.** Personal data is masked and lines that give orders are removed before the model sees anything.
- **Corrections become tests.** Each fix an underwriter saves is scored on the next prompt change, and a worse prompt cannot be released.

## Technical details

Python 3.12, FastAPI and one HTML page with plain JavaScript. The workflow is in `agent.py`: redact, screen, extract, verify sources, check the policy system for an existing record, retrieve guidelines by keyword, recommend. `model.py` is the only model call. With `ANTHROPIC_API_KEY` and `ANTHROPIC_MODEL` set it calls the Anthropic Messages API and falls back if the call fails. Without them, as on the live demo, a deterministic offline reader stands in, and the difference between prompts v1 and v2 is scripted to show how the release gate behaves.

Tests cover the four recommendations, source checking, masking and the injection screen, write authority by role, corrections, the release gate and the audit chain.

Not included: a real policy system, login (the role picker stands in for it), file uploads or PDF reading, and storage. State lives in memory and resets when the app restarts.

Run it:

```sh
docker build -t submission-agent . && docker run --rm -p 8080:8080 submission-agent
```
