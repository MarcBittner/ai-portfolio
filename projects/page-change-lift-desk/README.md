# Page-change lift desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://page-change-lift-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Did a change to some web pages cause the gain, or did something else? This compares changed pages
with similar unchanged ones, gives a range or says why there is no number, pools past releases into
a prediction for the next one, and checks earlier predictions against what happened.

The site, its pages and every figure are invented, so each release has a known true effect.

## Try it

Press **Guided tour**, or measure a release under **1**, rank actions under **3**, and paste your
own `page,week,clicks,changed` table under **5**.

## Method

Matched difference-in-differences on log weekly clicks; a pre-period check on weeks the matching
never saw; a 90% range no narrower than the same sum on untouched pages; shrinkage by kind of change
for predictions; time-ordered back-test. The assumptions and the no-number rules are on the page.
No model produces a figure.

`./run.sh setup && ./run.sh serve`
