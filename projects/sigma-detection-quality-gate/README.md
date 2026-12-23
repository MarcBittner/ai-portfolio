# sigma-detection-quality-gate

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://sigma-detection-quality-gate-demo.tanglement.dev

![a detection blocked by the quality gate](docs/screenshot.png)

A small security team relies on the detections that come with its SIEM. A rule that alerts on the nightly software job gets muted, and a rule whose log field was renamed stops firing without any error. This demo treats each detection as a file with its tests and guidance, and blocks it until it passes. All events, users and hosts are invented.

## Try it

1. The page opens on **Office document starts encoded PowerShell**, under *Pull request in review*. The verdict reads **Blocked: does not ship**: the software deployment tool sets it off.
2. Press **Add suggested filter**. The verdict turns to **Passes: ready for peer review and merge**, and the replay shows 1 alert on a real attack and 0 false positives.
3. Tick **Parser update renames process.command_line**. The same rule now raises no alert, and **Fields still arriving** fails. Untick it.
4. Press **Password spray followed by a successful sign-in**. The replay shows the attack, and one false positive from an office address after many people mistyped.
5. Press **Suspicious PowerShell (community import)**. It is blocked: no guidance, no test cases, and a vendor field name where a normalized one belongs.

You can also edit the rule text and press **Run quality gate**. **Reset rule** puts it back.

## Why it is built this way

- One file holds the use case, the rule, its test cases and the analyst guidance, so a reviewer sees them change together.
- A rule must be quiet on a week with no attack. Its own tests can pass while it is still too noisy to ship.
- The gate checks that each field still arrives. A renamed field raises no error anywhere else.
- Rules read normalized field names (ECS), not vendor log strings, so a new log source needs a parser change and not a new rule.

## Technical details

- Python 3.11, FastAPI, PyYAML. One static page, no build step. Nothing is stored; edits stay in your browser.
- Rule format: Sigma-style YAML with a subset of its modifiers (`contains`, `startswith`, `endswith`, `cidr`, `gte`, `lt`, `all`) and its condition words. The `correlation` (ordered stages) and `novelty` (first seen against a baseline) blocks are this project's own, not the Sigma specification.
- `content/detections` holds merged rules, `content/review` the rule under review, `content/imported` third party rules.
- Tests: pytest runs the gate over every merged rule, so CI blocks a rule that fails. It also covers ordering and time window, the parser rename, the Lucene output and bad input.
- `python -m detgate.gate content/detections` runs the same gate from a shell.
- Not included: a real SIEM or Graylog connection, pipelines and event definitions, dashboards and reports, adversary emulation runs, statistical anomaly detection, sign-in.

```sh
docker build -t sigma-detection-quality-gate . && docker run -p 8080:8080 sigma-detection-quality-gate
```
