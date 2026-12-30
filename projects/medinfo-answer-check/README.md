# Medical information answer check

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://medinfo-answer-check-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A medical information team wants AI to draft replies without releasing anything the approved
content does not say. This app checks each drafted sentence, flags possible side effects, product
faults and off-label questions, lets a named reviewer release only a clean answer, and holds a
model update that does worse on a fixed test set.

**Live demo: [medinfo-answer-check-demo.tanglement.dev](https://medinfo-answer-check-demo.tanglement.dev)**

The medicine, its statements, the questions and the drafts are made up.

## Try it

Press **Guided tour**, or:

1. Under **1**, pick a case and press **Check the draft**.
2. Edit the draft: change a dose, add a claim, and check again.
3. Under **3**, type a name and press **Release the answer**.
4. Under **4**, run the test set on both model versions.

## How it decides

- Each sentence is matched to the closest statement by shared words, then numbers, patient group, yes or no sense and status are compared.
- Questions are screened by word rules. They miss paraphrases, so a reviewer still reads everything.
- No live model is called: the drafts are recorded or typed by the visitor.

It keeps no data on the server.

## Run it

`./run.sh setup && ./run.sh serve`
