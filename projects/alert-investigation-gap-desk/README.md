# alert-investigation-gap-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://alert-investigation-gap-desk-demo.tanglement.dev

![Gap table with a blocked replay](docs/screenshot.png)

A security team lets software investigate its alerts first. The team then needs to know where those investigations fall short, and whether a fix is safe. This desk runs 23 alerts through the team's security tools, compares each verdict with the analyst's answer, and replays all of them before a change goes live. All alerts, people and tool records are invented.

## Try it

1. Press **Reset demo**. The top row reads **11 / 23** correct and **12** handed to an analyst.
2. In **2. Alert queue**, click **ALR-03**. The verdict is *needs analyst* because the identity provider and the tickets are not connected.
3. Tick **Connect change and travel tickets** and **Close as benign whenever a ticket matches**, then press **Replay all alerts**. The result is **Blocked**: ALR-11, a real attack inside a change window, would be closed. **Ship to live** stays greyed out.
4. Untick the **Close as benign** rule. Tick **Connect the identity provider**, **Add a playbook for OAuth consent grants** and **Connect the mailbox audit log**. Press **Replay all alerts**, then **Ship to live**. The top row now reads **22 / 23** correct.
5. Click **ALR-03** again. It is now *malicious*. Press **Approve response**.

## Why it is built this way

- **A tool that is not connected is never read as a clean result.** The step is shown as not checked, and a weak case goes to a person.
- **A ticket cannot explain away a strong attack signal.** Attackers work during change windows too.
- **A change ships only after a replay.** Any alert that was right and becomes wrong, or goes back to an analyst, blocks it.
- **The engine never sees the analyst's answer.** A test flips every answer and checks that no investigation changes.

## Technical details

- Python 3.11, FastAPI, one static page. REST API with docs at `/docs`.
- `connectors.py` holds one class per security product (SIEM, EDR, identity, cloud audit, threat intel, tickets, mailbox audit). `engine.py` holds the playbooks, the scoring and the replay.
- Tests: pytest covers verdicts, the replay gate and the API, and runs in CI.
- Not included: real product APIs, a language model (the investigation logic is fixed rules), sign-in, a database. Timings are simulated. State is shared by all visitors and resets on restart.

```sh
docker build -t alert-investigation-gap-desk . && docker run -p 8080:8080 alert-investigation-gap-desk
```
