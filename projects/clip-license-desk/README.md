# Clip license desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://clip-license-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A creator offers a video clip for a licence fee. This checks the clip history with SQL, predicts
views with a range from a model judged on newer clips only, and says whether to license, offer less
or pass. It also shows what the same model would have decided on unchecked data.

Every clip, number, fee and revenue rate is invented.

## Try it

Press **Guided tour**, or score a clip under **3** and open any clip in the queue under **4**.

## Method

Ridge regression on log views; time-ordered split; 80% range from residual quantiles; a category
median as the baseline. The reasons are associations, not causes.

`./run.sh setup && ./run.sh serve`
