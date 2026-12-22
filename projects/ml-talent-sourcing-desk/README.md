# ml-talent-sourcing-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://ml-talent-sourcing-desk-demo.tanglement.dev

![search results for an LLM evaluation role](docs/screenshot.png)

For a technical sourcer filling Data Science, Machine Learning and Research Scientist roles. Many strong people have a plain headline such as "Applied Scientist", so a search on profiles misses them. This desk searches what they have built as well, shows where the qualified people are, tests which first message gets replies, and hands the recruiter a brief with proof for each requirement. All people and numbers are invented.

## Try it
1. On **1. Search**, read the line under the search box and the four source counts. Edit **Boolean search** (for example add `NOT transformer`) and press **Run search** to see the counts change.
2. Open **2. Market map**. It shows which segments hold the qualified people and how many more there are if you drop one requirement.
3. Back on **1. Search**, press **Open** beside the first candidate. On **3. Outreach**, press **Draft message**. The line underneath says whether a model or the plain template wrote it.
4. Under **Message test**, press **Score the test**. Change **Replies** for message B to 9 and score again: the desk now says to keep testing and how many sends it needs.
5. Open **4. Handoff and funnel**. Each requirement shows the work that proves it. Press **Hand off to recruiter**, then read **Next hour** under the funnel.

## Why it is built this way
- The search really runs. It parses AND, OR, NOT, quotes and brackets and matches whole words, so a broken string gives an error instead of a wrong count.
- A candidate counts as qualified only when every requirement has a public trace behind it. The handoff button stays off until then, and the gaps become questions for the first call.
- A model writes the message, and code checks it names the person's work and the role and mentions no pay. A draft that fails, or a model that is busy, gives the template.
- A reply rate is shown with its 95% range, so a lucky week is not mistaken for a better message.

## Technical details
- Python 3.11 and FastAPI (`/docs` for the API), with a plain HTML and JavaScript page. No database.
- `boolean.py` is the search parser, `core.py` the search, market map, funnel and test arithmetic, `data.py` the seeded pool of 240 invented people.
- The message test is a two-proportion z-test with Wilson ranges; the number of sends needed assumes 80% power.
- Tests cover the parser, search, market map, message test, draft checks and handoff rule.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint; without it the template is used.
- Not included: live searches on outside sites (the x-ray strings are for you to paste), an applicant tracking system, sign-in, sending messages.

```sh
docker build -t ml-talent-sourcing-desk . && docker run -p 8080:8080 ml-talent-sourcing-desk
```
