# advisory-ai-design-gate

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://advisory-ai-design-gate-demo.tanglement.dev

![design gate screen](docs/screenshot.png)

A wealth management firm wants AI in its advisors' work and has to decide where a language model belongs, what it may see, and whether it is safe to release. This app does all three on a small example: it recommends an approach for each workflow step, drafts a client review letter under a data contract, and runs a release gate. The firm, advisors and households are invented.

## Try it

1. Under **LLM, rules, platform AI or plain software?**, find **File the meeting recording against the client** and tick **Client reads it**. The recommendation changes from *Platform-native AI* to *LLM with human review*.
2. Choose **Signed in as** *Advisor South*, **Household** *Cedar*, and press **Prepare brief**. The meeting note holds a planted instruction, so it is listed under **Held back** and never reaches the model.
3. Choose *Alder* for the household and press **Prepare brief** again. You get a refusal, because that household belongs to another advisor.
4. Choose *Advisor North* with *Alder*, press **Prepare brief**, then **Approve draft**. The approval appears in the **Audit trail**.
5. Press **Run release gate** to see **Ship**. Clear **Note screen** and run it again: the verdict is **Hold** and the failing case is marked.

## Why it is built this way

- The approach for a step follows written rules about its inputs and risk, so an architect can read the reason and disagree with a specific line.
- Drift from the target allocation is arithmetic. The model is given the figure and never calculates it.
- Permissions and withheld fields are applied before the prompt is built, because a model cannot leak what it never received.
- Every draft is checked by code. A draft that promises a return, states a wrong amount or quotes a private number is replaced by a plain template, and the screen says so.

## Technical details

- Python 3.11 and FastAPI (API docs at `/docs`), with a single page in plain JavaScript. One Docker image, no database.
- `contract.py` holds the business objects, their source system, the roles that may read them and the fields withheld from models.
- The release gate has benchmark, permission and red-team cases. Red-team cases feed the checks scripted hostile replies, so results repeat; they test the controls, not a particular model.
- Tests: pytest, including that switching off any one control turns the gate to Hold. Run in CI.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it the template is used.
- Not included: real sign-in (the user picker stands in for it), retrieval over documents, stored audit records. The note screen is a pattern match and would miss a carefully worded instruction.

```sh
docker build -t advisory-ai-design-gate . && docker run -p 8080:8080 advisory-ai-design-gate
```
