# Sigma detection quality gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://sigma-detection-quality-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![PyYAML](https://img.shields.io/badge/PyYAML-rules-CB171E?logo=yaml&logoColor=white)](https://pyyaml.org/)

A small security team relies on alert rules. A rule that fires on the nightly software job gets
muted, and a rule whose log field was renamed stops firing without any error. This app treats each
rule as a file with its tests and guidance, and blocks it until it passes a set of checks.

**Live demo: [sigma-detection-quality-gate.demo.tanglement.ai](https://sigma-detection-quality-gate.demo.tanglement.ai)**

All events, users and hosts are invented.

![A rule under review, blocked by the quality gate](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/sigma-detection-quality-gate/docs/main.webp)

## Try it

1. The page opens on **Office document starts encoded PowerShell**, under **Pull request in review**. The verdict is "Blocked: does not ship": one test case fails and the rule alerts five times on a week with no attack.
2. Press **Add suggested filter**. The verdict becomes "Passes: ready for peer review and merge", and the replay shows one alert on a real attack and no false positives.
3. Tick **Parser update renames** `process.command_line`. The rule now raises no alert and the "Fields still arriving" check fails. Untick it.
4. Press **Password spray followed by a successful sign-in**. It passes, yet the replay shows one false positive next to the attack.
5. Press **Suspicious PowerShell (community import)**. It is blocked for missing guidance, missing test cases and a vendor field name.

You can also edit the rule text and press **Run quality gate**. **Reset rule** puts it back.

## What it does

- **Pull request in review.** The list of rules, with merged and imported ones below it.
- **Quality gate.** The checks, each with its reason, and the result of each test case.
- **Replay of today's events.** Which events each alert came from, marked attack or false positive.
- **Analyst guidance.** The response steps and tuning note written in the rule file.
- **ATT&CK backlog.** Techniques not yet covered by a passing merged rule come first, then the covered ones, each group ordered by a score.

## Why it is built this way

- **One file holds the use case, the rule, its tests and the guidance.** A reviewer sees them change together.
- **A rule has to pass tests of both kinds.** The limit: the author writes the cases, and only the first 30 events of a case are run.
- **A rule must raise no alert on five days without an attack.** Its own tests can pass while it is still too noisy. Those days are generated, and a rule that alerts only on first sightings cannot fail here, because the same days are its memory.
- **A field the rule reads must appear in today's events.** A field in the app's schema that no event carries fails this check. It passes while any event, of any log type, still carries it.

The replay of today's events is shown to the reviewer and does not decide the verdict.

![The same rule passing after the suggested filter](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/sigma-detection-quality-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[One static page] --> A[FastAPI app]
  C[YAML rule files] --> A
  A --> P[YAML parser and field checks]
  P --> E[Rule engine]
  D[Generated baseline and today's events] --> E
  E --> G[Verdict, alerts and query]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Rules | YAML files read with PyYAML |
| Page | One static HTML file, no build step |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. From the project folder:

```bash
pip install -e ".[dev]"
pytest -q
python -m detgate.gate content/detections
python -m detgate
```

Then open http://127.0.0.1:8080. The third command runs the same gate from a shell and exits with an error if a rule fails.

## Technical details

- **Rule format:** Sigma-style YAML with the modifiers `contains`, `startswith`, `endswith`, `cidr`, `gte`, `lt` and `all`, and conditions built from `and`, `or`, `not`, brackets, `1 of` and `all of`.
- **Field names:** rules use normalized names in the style of the Elastic Common Schema. A vendor name such as `CommandLine` fails, and for some common ones the message says which name to use.
- **Input limits:** a rule of up to 12,000 characters, without YAML aliases. Up to 12 test cases of 30 events each are run.
- **Folders:** `content/detections` holds merged rules, `content/review` the rule under review and `content/imported` third party rules.
- **Data and privacy:** events are written in the code. The server evaluates the rule you send and does not store it.
- **Tests:** pytest runs the gate over the merged rules and covers stage ordering, the time window, the field rename, the query output and bad input.
- **Limits:** no connection to a real log system, no statistical anomaly detection and no sign-in.
