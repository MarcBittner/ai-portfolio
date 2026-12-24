# From AI prototype to production, gate by gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-pipeline.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Teams often have an AI prototype that works on a laptop and no clear list of what stands between
it and production. This app checks a small example repository, proposes a patch for each
failure, and applies one only after a named approval. Apply is simulated.

**Live demo: [agent-pipeline.demo.tanglement.ai](https://agent-pipeline.demo.tanglement.ai)**

The repository, account ids and tokens are invented.

![Six gates, a score and the ranked findings of the example repository](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-deployment-pipeline/docs/main.webp)

## Try it

1. Open the page. The repository is already analysed, with a score of 52 out of 100 and five findings.
2. Press **5. Token gate**. The page shows that the HS256 sample token is accepted under the unfixed settings.
3. Press **3. Try the oversized change**. The proposal is blocked at 33 resource instances against a limit of 12, and a smaller slice for dev alone is offered.
4. Press **4. Approve and apply a fix**. The first fix that fits is applied, the score goes from 52 to 64, and the audit log gets an entry with a hash of the change.
5. Press **5. Token gate** again. The same HS256 token is now rejected.

## What it does

| Part | What it does |
|---|---|
| Pipeline run | Runs 24 checks grouped into six gates and shows whether deploy can be approved |
| Findings, ranked | Orders failures by severity, then by how much each fix touches |
| Proposed change | Shows the diff, the simulated plan counts and the blast radius, with approve and apply |
| Audit log | Records approver, diff hash and the score before and after |
| Token gate | Judges sample tokens using settings read from the repository's login module |
| Eval | Runs the checks against example and generated repositories and scores them against the planted defects |

## How the AI is kept honest

- **Code decides findings, patches and blast radius.** A model only words the summary and the pull request text. While findings remain, its wording appears beside the computed sentence when it contains the check id and the score or blast radius. The rest of what it says is not checked.
- **Apply needs an approval first.** The server refuses to apply a proposal that was not approved, and refuses to approve a blocked one. The approver is only a name sent with the request, prefilled on the page, with no sign-in behind it.
- **An outdated proposal is refused.** If a file the proposal changes has changed since, apply fails. Files it does not change are not compared.
- **The limit counts resources.** An edit to the workflow, login code or agent manifest counts as 0 instances and passes the limit.
- **The eval re-checks patched files.** It applies each patch for a planted defect it finds and requires that finding to disappear with no new one. The defects are planted by the same project.

![A blocked proposal with its plan counts and the smaller slice](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-deployment-pipeline/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  R[Example repository in memory] --> C[Checks and patches]
  A --> C
  C --> P[Proposal, approval, simulated apply]
  P --> R
  A -->|wording only| G[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, pydantic, PyYAML |
| Page | One static HTML file, no build step |
| Data | In memory, a fresh copy on each page load |
| AI | Optional chat model gateway, set with `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/agent-deployment-pipeline
./run.sh setup
./run.sh test
./run.sh eval
./run.sh demo
./run.sh serve
```

Then open the local address that the last command prints.

## Technical details

- **Checks:** repository template files, the OpenTofu module and the environment files that use it, the GitHub Actions workflow, the JWT login code, the agent manifest and one monitoring check.
- **How checks read files:** a YAML parser, a block scanner and text patterns, each covering a small part of each format. This does not replace a policy scanner.
- **Token gate:** judges token claims using settings read from the login module, such as the algorithm list. It does not verify signatures.
- **Model:** with no gateway, or after an HTTP error status, the computed text is shown alone with a label. A malformed reply can make the request fail.
- **Sessions:** the server keeps the 300 most recently used session copies in memory. A restart clears them.
- **Not included:** no real cloud account, plan or apply, and no sign-in.
