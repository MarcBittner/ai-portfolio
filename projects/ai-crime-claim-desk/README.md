# AI crime claim desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ai-crime-claim-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A threat research team is asked what criminals really do with AI. Sellers claim full autonomy.
This app grades each post by the evidence behind it, then answers customer questions and writes
briefings that cite the records they rest on.

**Live demo: [ai-crime-claim-desk-demo.tanglement.dev](https://ai-crime-claim-desk-demo.tanglement.dev)**

All posts, actors, accounts and the company are made up.

## Try it

Press **Guided tour**, or:

1. Under **1**, tick evidence on a post. The supported level moves; the claimed level does not.
2. Under **2**, pick a customer question.
3. Under **4**, switch the briefing to the ISAC note. Identities drop out.

## How it decides

- The claimed level comes from the words of the post.
- The supported level comes only from evidence: a claim alone is level 1; a sample is level 2; an agent run log is level 3; an unattended run log matched by victim telemetry is level 4.
- Text aimed at AI tools is flagged and changes no grade.
- Fixed rules, no language model. Nothing is stored on the server.

## Run it

`./run.sh setup && ./run.sh serve`
