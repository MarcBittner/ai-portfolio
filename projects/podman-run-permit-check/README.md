# May this program run on our servers?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://podman-run-permit-check.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Podman Quadlet](https://img.shields.io/badge/Podman-Quadlet-892CA0?logo=podman&logoColor=white)](https://docs.podman.io/en/latest/markdown/podman-systemd.unit.5.html)

A team wants to run a program on a company Linux server. Someone has to say yes or no, and if no, what to change. This app checks the request against eleven rules, shows the line that fixes each broken one, and writes the install files once all hold.

**Live demo: [podman-run-permit-check.demo.tanglement.ai](https://podman-run-permit-check.demo.tanglement.ai)**

The teams, images, registry, digests and rules are made up.

![A refused request with the line that mends each broken rule](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/podman-run-permit-check/docs/screenshot.png)

## Try it

1. Keep **Reports team: report-builder** and press **Check this request**. It is refused, 2 of 11 rules broken: **Read-only file system** and **Log in a named folder**. The program writes its log beside itself.
2. Press **Try: let it write to /opt/report**. It is still refused. **Program and system stay locked** says the program could now be rewritten.
3. Press **Mend it** under that rule. The log moves to a folder of its own, using a setting the program already reads.
4. Press **Mend it** under **Read-only file system**. It passes. You see the service file, the systemd unit Podman made from it and the Ansible playbook.
5. Choose **Payments team: card-notify** and press **Check this request**. It breaks three rules: root inside, a port below 1024 and a password in plain text.

## What it does

| Part | What it does |
|---|---|
| Request | Five made-up requests, each a form of thirteen fields you can edit |
| Answer | Passed, or refused with one sentence and the mending line for each broken rule |
| Service file | A Quadlet `.container` file, the short form of a systemd service |
| Unit | What Podman's generator writes from that file, with the full `podman run` command |
| Playbook | Ansible tasks that install the file for an account without root |
| Reset sample data | Brings back the first visit |

## Why it is built this way

- **Podman reads the file, not an imitation.** Each passed file goes to Podman's `quadlet` program with `-dryrun`. An error from it refuses the request. It starts no container.
- **The generator already caught something.** The latest documentation lists `Memory=`, but the 5.4 generator refuses it. So the limit is written as `PodmanArgs=--memory=`.
- **A mend is a change to the request, then a fresh check.** No rule is switched off. The log rule and the locked program rule pull against each other, so the easy way out is refused. Where a program has no log setting, the app offers no line and says why.
- **A typed line break cannot add a setting.** Every field has one strict pattern, and any control character is refused. A test tries it on all thirteen fields.
- **Forty expected answers were written before the rules.** The server counts how many match and shows the number on the page.

![The passed request with its service file](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/podman-run-permit-check/docs/detail.png)

## Who runs it this way

These pages were opened while building.

- [Podman's Quadlet documentation](https://docs.podman.io/en/latest/markdown/podman-systemd.unit.5.html): a systemd generator turns `.container` files into services.
- [The Ansible Podman collection](https://docs.ansible.com/ansible/latest/collections/containers/podman/podman_container_module.html): its container module can write such files with `state: quadlet`.
- [The containers policy file](https://github.com/containers/image/blob/main/docs/containers-policy.json.5.md): a server can restrict where images come from and require signatures. This app does not write that file. Its repository is now read-only.
- [Rootless Podman's limits](https://github.com/containers/podman/blob/main/rootless.md): by default it cannot open ports below 1024.

## Architecture

```mermaid
flowchart LR
  B[Browser page] -->|form| A[FastAPI]
  A --> F[form.py: strict fields]
  F --> R[rules.py: eleven rules and mends]
  R -->|passed| S[service.py: .container file]
  S --> Q[Podman quadlet -dryrun]
  Q -->|unit accepted| P[Ansible playbook]
```

## Stack

| Layer | Choice |
|---|---|
| Page | HTML, CSS and JavaScript, no framework |
| API | Python 3.11, FastAPI, Uvicorn |
| Service check | Podman's `quadlet` program, taken from the Debian package while the image is built |
| Playbook | Built with PyYAML from Ansible's own modules |
| Tests | pytest, ruff, `ansible-playbook --syntax-check` |
| Container | Docker, `python:3.11-slim` |

## Run it

Needs Docker, and Python 3.11 for the tests.

```bash
cd projects/podman-run-permit-check
docker build -t run-permit .
docker run --rm -p 8080:8080 run-permit          # open http://localhost:8080
bash ../../scripts/ci/run-project.sh podman-run-permit-check   # lint and tests
```

## Technical details

- **Privacy:** the server stores nothing, and the form lives in your browser. A typed plain password never reaches a file.
- **Limits:** each field has a length limit, the request body has one too, and the generator gets ten seconds.
- **Data:** five sample requests and forty test requests, all made up.
- **Tests:** the rules, each mend, the refused line breaks, the generator's answer, and the playbook's syntax.
- **Assumption:** every service runs under its own account without root.
- **Not checked on a server:** no container was started, and the playbook was only syntax checked. SELinux labels and folder ownership are untried. The generator is Debian's Podman 5.4, not Red Hat's build.
- **Left out:** running containers, browsing a registry, image signatures, Kubernetes and sign-in.
- **Main choice:** the playbook copies the checked file byte for byte. The option not taken was the Ansible module's `state: quadlet`, which writes its own file.
- **At ten times the size:** rules would move to versioned policy files with exceptions that expire.
- **Personal data:** none is asked for, so nothing is held.
