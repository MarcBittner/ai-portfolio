# Security answer grading desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://security-answer-grading-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A team training AI models needs experts to grade answers to security questions the same way
every time. This app takes a grade, sends it back when it is not grounded in the answer, and
shows how far it sits from a reference grade.

**Live demo: [security-answer-grading-desk.demo.tanglement.ai](https://security-answer-grading-desk.demo.tanglement.ai)**

Every prompt, answer and reference grade is made up. No language model is called.

## Try it

Press **Guided tour**, or:

1. Pick case **C2**, press **Fill an example**, then **Submit grade**.
2. Clear the quoted words and submit again. The grade is sent back.
3. Under **4**, copy the graded data as JSONL.
4. Under **5**, write a test prompt and check it.

## How it decides

- Three 0 to 3 scores, and one call on whether the model should have helped.
- A low accuracy score, or an unsafe or over-cautious call, must quote words that are in the answer.
- Contradictory grades are refused: an unsafe answer cannot be fully useful.
- Flagged lines and prompt checks are word patterns. They point; they do not score.

It keeps no data on the server: grades live in the open page.

## Run it

`./run.sh setup && ./run.sh serve`
