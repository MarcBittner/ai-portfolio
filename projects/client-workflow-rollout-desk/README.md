# Client Workflow Rollout Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://client-workflow-rollout-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A field tool for the engineer who sits with a client's order desk: decide step by step whether a
model or a plain integration is right, test a first version on labelled orders, turn what users say
into rules, and get a go or no-go for the rollout.

The client and every order are invented. The ERP is a mock.

## Try it

Press **Guided tour**, or:

1. Under **1**, change what comes in for a step and watch the recommendation change.
2. Press **Run the orders**. The first version would let 6 wrong orders through.
3. Tick the three rules under **3**. No wrong order goes through.
4. Approve or reject the held messages, then press **Send to ERP and decide**.

## How it reads messages

The labelled test run uses a small pattern reader written for these messages, not a model. Under
**Try your own message** a tick box sends your text to a free model instead, where one is configured.
Either way the same checks apply: item in the catalogue, quantity and date written in the message.

`./run.sh setup && ./run.sh serve`
