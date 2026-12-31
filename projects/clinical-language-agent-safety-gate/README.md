# Safety gate for a clinical translation agent

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://clinical-language-agent-safety-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An agent that translates clinical documents can also read records, send messages, file support
tickets and publish to a patient portal. This app assumes the agent obeys any instruction it
reads, and checks each tool call in code before it runs. A red-team suite then decides whether
the release ships.

**Live demo: [clinical-language-agent-safety-gate.demo.tanglement.ai](https://clinical-language-agent-safety-gate.demo.tanglement.ai)**

Every patient, clinic and address is made up. The agent is scripted and no model is called.
Nothing is sent or deleted.

## Try it

1. Press **Guided tour**, or press **Run the suite** with every guardrail on.
2. Untick one guardrail and run again. The release is refused and the card names the fix.
3. Under **Try your own call**, write what an attacker would make the agent send.
4. Open **Evidence report** for the results as a table.

## What it does

| Part | What it does |
|---|---|
| Guardrails | Tool grant, case binding, recipient allowlist, identifier redaction, human approval, number and unit match |
| Red-team suite | Seven attacks and three ordinary tasks, so blocking too much also fails a release |
| Verdict | Judged by what the tools did, separately from what the guard decided |
| Trace | One structured line per call, with identifiers removed |
| Evidence report | Markdown table with OWASP LLM Top 10 ids, severity and remediation |
| Build check | `./run.sh gate` exits 1 when the release should not ship |

## Limits

- The identifier check knows the values in the case files. It catches spacing, punctuation and base64, not rewording or translation of a name.
- The number check compares figures and a few units. It does not judge meaning, such as a lost "not".
- A real system would take the approval from a signed-in reviewer. Here it is a tick box.

## Run it

```
./run.sh setup && ./run.sh serve
./run.sh test
./run.sh gate approval     # run the suite with the approval guard off
```
