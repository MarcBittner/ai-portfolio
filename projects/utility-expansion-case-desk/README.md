# Utility Expansion Case Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://utility-expansion-case-desk.demo.tanglement.ai)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

A team sells smart meter analytics to utilities. It has to choose what to offer each utility next,
put a value on it, write the proposal and answer the RFP without saying more than it can support.

**Live demo: [utility-expansion-case-desk.demo.tanglement.ai](https://utility-expansion-case-desk.demo.tanglement.ai)**

Every utility, price, fact and figure is invented.

![A made-up AI pitch with its wrong figures and promises listed, approval closed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/utility-expansion-case-desk/docs/screenshot.png)

## Try it

The page opens with a five-step guided tour. By hand:

1. Pick a utility. The modules it does not have yet are ranked by 3-year net.
2. Change the take-part rate or the fee. The value, net, break-even point and three scenarios follow.
3. Press **Load a sample AI-written pitch**, then **Check the text**. Unsupported numbers and promises are listed and approval stays closed.
4. Press **Start from computed draft**, check again, and approve.
5. In the RFP tracker, review the drafted answers. Two questions have no approved fact and wait for an expert.

## How it works

- **Figures come from code.** `rules.py` computes the case from the assumptions in `data.py`.
- **The proposal draft is a template** filled from the case. The "AI-written" sample is a fixed text with
  faults planted in it; the demo calls no language model.
- **The checker** matches each number against the case figures of the same kind (money, percent, count),
  allowing only the rounding of the last digit written, and flags promise words. Limit: it does not know
  whether a right number is used in the right sentence, and numbers written as words pass. A person approves.
- **RFP answers come from a short approved fact list.** A question with no fact gets no draft.
- Nothing is stored on the server and nothing is sent.

## Run it

```
pip install -e ".[dev]"
pytest
uvicorn casedesk.app:app --reload
```
