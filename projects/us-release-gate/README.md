# US release gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://us-release-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A product platform is shared worldwide and has to ship into a US deployment. This checks one
deployment before release: what data leaves, whether the units match the tested versions, which
requirements have current proof, which risks have an owner and a date, and whether US additions
stay on the shared platform or have become a separate copy.

The boats, sites, people, documents and risks are made up. It is not an ITAR or cybersecurity
determination.

## Try it

1. Press **Take the guided tour**, or pick a site and read what stops the release.
2. Press a fix. The decision is worked out again.
3. Take a new version from Global Engineering: units and test records fall behind.
4. Copy the release record.

## Limits

- The rules are a small fixed set written for this demo, not a reading of any regulation.
- Test records and fixes are simulated. Nothing is installed or sent anywhere.
- Changes live in your browser only; reloading starts over.

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/us-release-gate
./run.sh setup && ./run.sh test && ./run.sh serve
```
