# cloud-image-publish-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://cloud-image-publish-desk-demo.tanglement.dev

![cloud image publish desk screen](docs/screenshot.png)

A team that ships Linux images to public clouds has two daily worries. A bad image must not reach any region, and the package mirrors that new machines install from must stay fresh. This desk tests one image build in every cloud region, publishes only what passes, and raises an alert with a runbook when a mirror falls behind. The clouds and mirrors are simulated and all data is invented.

## Try it

1. Press **Reset**, then **Run tests**. You see 17 passed and 1 failed: `azure/westeurope/arm64` fails **cloud-init** and is listed first.
2. Press **Promote**. It is refused. Press **Promote passing, hold failed**: 17 targets are published and 1 is held.
3. Press **Apply image fix**, then **Run tests**, then **Promote**. All 18 targets are published.
4. Under Archive mirrors keep **aws/eu-west-1** and **stops syncing**, then press **Break mirror**. The mirror card shows **ALERT: page** and a runbook appears.
5. Press the four runbook buttons in order, from **1. Confirm with the mirror check** to **4. Verify and return traffic**. The alert clears. Press **Write post-mortem** to get the timeline, impact and actions.

The state is shared by everyone who has the page open. **Reset** starts over.

## Why it is built this way

- **Promotion is refused by default.** A failed or untested target is never published. Holding one region is a separate, visible choice, so one bad region does not stop the other seventeen.
- **Alerts use two time windows.** A page needs a high burn rate over both 1 hour and 5 minutes. A short blip does not wake anyone, and a fixed problem stops alerting quickly.
- **One definition of each SLO.** The screen and the Prometheus rules in [infra/alert-rules.yaml](infra/alert-rules.yaml) come from the same code. A test fails if the file drifts.
- **The mirror check reads real mirror files.** It checks the age of the `Release` file and the SHA256 of a package index, the same way for the simulation and for a real mirror.

## Runbook: mirror freshness

1. Run the mirror check and note the age and the hash result.
2. Point the region's clients at a healthy mirror, same cloud first.
3. Resync the broken mirror.
4. Run the check again, then return the traffic.

## Runbook: publication

1. Read the failed check for the held target.
2. Fix the image and rebuild that target only.
3. Run the tests again. Publish only when they pass.

## Technical details

- Python 3.11 and FastAPI, one process, state in memory. A plain HTML and JavaScript page.
- [checks.py](src/imagedesk/checks.py): the image test suite, written against a small probe interface.
- [repo.py](src/imagedesk/repo.py): `Release` file parsing, age and hash checks.
- [slo.py](src/imagedesk/slo.py): error budgets, multiwindow burn rate, rule generation. `/metrics` serves the gauges the rules read.
- [infra/main.tf](infra/main.tf): Terraform for the AWS mirror hosts, driven by the same [fleet.json](src/imagedesk/fleet.json) as the app. It passes `terraform validate` and has never been applied.
- Tests cover the mirror check, promotion blocking and holding, both mirror faults and the runbook order, the alert windows, the rule file and the API.
- Not included: real cloud accounts, real image boots, signature checks, Terraform for the other three clouds, a database or a login.

Check a real mirror:

```
PYTHONPATH=src python -m imagedesk.mirrorcheck http://deb.debian.org/debian sid
```

Run the app:

```
pip install -e '.[dev]' && uvicorn imagedesk.api:app --port 8080
```
