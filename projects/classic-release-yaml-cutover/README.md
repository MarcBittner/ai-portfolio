# classic-release-yaml-cutover

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://classic-release-yaml-cutover-demo.tanglement.dev

![main screen](docs/screenshot.png)

A team that moves an old Azure DevOps release onto a pipeline file can lose its safety rules without noticing. The new pipeline runs, but it may ship to production with nobody's approval. This demo plays the same situations through the old release and the new file, and refuses the switch until both behave the same. The release, names and apps are invented.

## Try it

1. Press **1. Convert the tasks**. The banner reads **7 of 9 situations behave differently**. For a plain merge to main, the classic release says Prod **waits for approval**, and your YAML says Prod **deploys**.
2. Press **4. Cut over**. It is refused, and the banner lists the seven situations.
3. Press **2. Add controls to the YAML**. Branch conditions, queue behaviour and secret scope are now in the file, but 5 situations still differ. Approvals and gates cannot be written there.
4. Press **3. Set environment checks**, then **4. Cut over**. All 9 rows read **Same** and the banner reads **Cleared to cut over**, with the steps to take next.
5. In the **azure-pipelines.yml** box, change `environment: billing-prod` to `environment: billing-production`, then press **Rehearse**. The mistyped name has no checks, so Prod deploys unapproved and cut over is refused again. **2. Add controls to the YAML** puts the file right.

## Why it is built this way

- It compares behaviour, not text. A classic release and a YAML file have no lines in common, so each is played through the same situations and the outcomes are compared.
- The YAML is read back from the box, not taken from the converter. Hand edits are judged the same way as generated files.
- Anything the rehearsal cannot read counts as not passed. An unread condition could be the one that lets a build into production.
- The server decides the cut over. It runs the rehearsal again when you ask, so the screen cannot wave it through.

## Technical details

- Python 3.11, FastAPI, PyYAML, and a page in plain HTML and JavaScript. No database and nothing stored: your YAML and checks are sent with each request.
- `convert.py` writes the YAML and lists the environment checks. `rehearse.py` reads the classic release and the YAML separately into the same form and plays nine situations through both.
- Tests cover the gaps left by a tasks-only conversion, the file and the checks each falling short alone, a mistyped environment name, a condition without `succeeded()`, the default lock behaviour, a removed step, unreadable YAML, and the refused and allowed cut over.
- Not included: a connection to Azure DevOps, so the rules are modelled and no real pipeline runs. The input is one built-in, trimmed release definition that writes task ids as names. The reader handles one job per stage, task steps, and branch conditions of the form shown. Templates, matrix jobs, schedules and most check types are not read.

```sh
docker build -t classic-release-yaml-cutover . && docker run -p 8080:8080 classic-release-yaml-cutover
```
