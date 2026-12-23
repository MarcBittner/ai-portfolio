# patch-window-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://patch-window-desk-demo.tanglement.dev

![patch window desk screen](docs/screenshot.png)

A cloud engineer looks after the servers behind a public health data website and the desktops of about 180 analysts. Patches must not land on a website release, scan findings must be tracked until there is proof they are gone, and a new desktop image must not break anyone's tools. This desk does those three things and drafts the weekly note to the client. All data is invented.

## Try it

1. Press **Plan patch windows**. Each server gets a date in the **Patch window** column. web-01 and web-02 get different days, and no date is next to a website release.
2. Set the **Patch window** of web-01 to 4 March 2027. It is refused because of the *Website data refresh*.
3. Press **Close** on POAM-001. It is refused because the scan still reports it. Press **Mark patched** on web-01, then **Import new scan**, then **Close**. The item closes and names the scan as evidence.
4. Press **Run smoke checks**, then **Release to next group**. The pilot is held because R cannot install a package. Press **Rebuild package repository**, **Run smoke checks** and **Release to next group**. 12 of 180 desktops now have the new image.
5. Press **Draft weekly update**. You get a plain-English note, with a line saying who wrote it and what was checked.

## Why it is built this way

- A POA&M item (plan of action and milestones) closes only when a later scan stops reporting it. Marking a server patched is not proof.
- Patch dates are checked on the server side, so a release collision or patching both web servers on one day cannot be saved.
- A desktop group receives the image only after the group before it passes every check.
- A language model may word the client note, but code rejects any number that is not on screen, and any note that hides overdue or over-budget items. Then a fixed template is used.

## Technical details

- Python 3.11 and FastAPI (`/docs`), with a plain JavaScript page. State is in memory, shared by visitors, and resets on restart.
- `infra/poam-alerts.yaml` is a CloudFormation template for a scheduled Lambda (`src/patchdesk/alert.py`) that publishes overdue items to SNS. It is tested with stand-in S3 and SNS clients and has not been deployed.
- Tests: pytest covers the window rules, scan evidence, the staged rollout, the note checks, the Lambda handler and the template wiring. CI runs them.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it the fixed template is used.
- Not included: real scanner, AWS or WorkSpaces connections, sign-in, and saved history. Scan results, checks and costs are sample data.

```sh
docker build -t patch-window-desk . && docker run -p 8080:8080 patch-window-desk
```
