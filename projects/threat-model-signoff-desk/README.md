# Threat model sign-off desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://threat-model-signoff-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A security consulting team wants AI to speed up threat models without sending a client anything
nobody has checked. This app raises threats from a recorded system, takes AI drafts, blocks the
ones that do not match the record, and writes an executive brief from signed risks only.

**Live demo: [threat-model-signoff-desk.demo.tanglement.ai](https://threat-model-signoff-desk.demo.tanglement.ai)**

The client and its system are made up.

## Try it

Press **Guided tour**, or:

1. Under **2**, press **Draft for all**. Some drafts come back blocked, each with the reason.
2. Type a name under **3** and press **Sign** on a risk. It appears in the brief under **4**.
3. Under **1**, fix a fact. The threat it caused goes away, and signatures that relied on the old facts stop counting.

## How it decides

- Fixed rules raise threats from facts such as "sign-in needs a second factor".
- A draft must name a component in the record and cite facts that match it.
- Score is likelihood times the value of the component. The way in is the shortest chain of calls from an internet-facing part.
- Drafts come from a language model where one is configured, otherwise from recorded samples, two of them wrong on purpose. The page says which.

It keeps no data on the server: facts, drafts and signatures live in the open page.

## Run it

`./run.sh setup && ./run.sh serve`
