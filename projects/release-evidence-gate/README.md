# Release evidence gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://release-evidence-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A team in a regulated setting has to say whether a release may go out, and show why later. This app
collects the results of its security scans, applies one policy, records who accepted what for how long,
and writes the evidence record. It also gives a starting pipeline for Azure DevOps or GitHub Actions.

**Live demo: [release-evidence-gate.demo.tanglement.ai](https://release-evidence-gate.demo.tanglement.ai)**

The releases, people and findings are invented.

![A held release with its reasons and findings](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/release-evidence-gate/docs/main.png)

## Try it

Press **Start the guided tour**, or:

1. **Work order API 2.4** for Production is held, with each reason listed.
2. Press **Mark fixed** on the leaked password and on the library flaw.
3. On the SQL flaw press **Ask for an exception**, name an approver other than the author, give a reason and record it. The decision turns to SHIP.
4. Press **Load an example report**, then **Add report**. A new high finding holds the release again.

## Policy

| Rule | Test | Production |
|---|---|---|
| Leaked secret | holds, no exception | holds, no exception |
| Critical finding | holds | holds |
| High finding | listed | holds |
| Code, dependency and secret scans (plus infrastructure scan for Terraform) | required | required |
| Parts list (SBOM) and signed artifact | | required |
| Running-app scan (not for Terraform) | | required |
| Longest exception | 7 days critical, 30 high, 90 medium, 180 low | the same |

## Run it

```bash
cd projects/release-evidence-gate
pip install -e ".[dev]"
pytest -q
uvicorn regate.api:app --port 8080
PYTHONPATH=src python -m regate prod reports/*.sarif   # exit 1 holds the release
```

## Limits

- The scans are not run here: the app reads their results. The sample results are written by hand.
- The pipeline templates have not been run in an Azure DevOps or GitHub organisation.
- The command line judges SARIF findings only. Missing evidence and exceptions are handled on the page.
- There is no sign-in, so the approver's name is taken as typed.
- The NIST SP 800-218 practices beside each check are a starting map, not an audit result.
- Nothing is stored; decisions are lost when the page is reloaded.
