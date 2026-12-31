# Is the release really done?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://hybrid-release-check.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A pipeline can pass while one cluster still runs the old image or one server was skipped.
This tool reads what Argo CD and Ansible or AWX report and says **promote** or **hold**, with the
reason for each target and the commands to look at next. It runs nothing.

**Live demo: [hybrid-release-check.demo.tanglement.ai](https://hybrid-release-check.demo.tanglement.ai)**

Sample services, hosts and digests are made up.

## Try it

The page opens with a four-step tour. Or paste your own `argocd app get NAME -o json` and job output.

## What holds a release

| Target | Held when |
|---|---|
| Argo CD application | not Synced, not Healthy, last sync failed, another image digest or only a tag, another commit than the one given |
| Server | failed or unreachable in PLAY RECAP, or listed as expected and absent |

Ignored and rescued tasks are shown as warnings. Whatever was not given is listed as not checked.

## In a pipeline

`python -m app.check` exits 0 for promote, 1 for hold and 2 for unreadable input.
[`deploy/gitlab-ci.yml`](deploy/gitlab-ci.yml) is an example GitLab job; it has not been run against a live cluster.

## Run it

```
pip install -e '.[dev]'
pytest
uvicorn app.main:app
```

## Limits

It judges only the text it is given, so old output gives an old answer. It reads the image digest
from the application's image list, which holds a digest only when the manifests deploy by digest.
