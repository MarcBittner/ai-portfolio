# gtm-capability-roadmap-board

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://gtm-capability-roadmap-board-demo.tanglement.dev

![ranked GTM requests and the lead-to-cash view](docs/screenshot.png)

Sales, finance, marketing and customer teams all want changes to the same CRM, quoting and contract systems, and there is never room for everything. This board ranks the requests, shows what a choice pushes out, records how each change will be accepted, and blocks release until it passed user testing. All teams, requests and figures are invented.

## Try it

1. Press **Reset sample data**. Twelve requests appear, ranked and placed in Q1, Q2, Q3 or Deferred, with a count of them at each step from lead to cash.
2. Click **Custom quote layout builder**, type a reason in **Reason for the override**, choose **Q1** and press **Pin to quarter**. **What that decision moved** lists every request that shifted.
3. Press **Show list for IT** to see the single ranked list, including your reason.
4. Click **Block quotes above the discount limit without approval**, press **Draft requirements with AI**, read the three criteria, then press **Approve criteria for build**.
5. Mark the three results, choose **Finance** as the **UAT tester's team** and press **Save UAT results**: release is blocked, because the requesting team cannot test its own SOX change. Choose **Sales**, set all three to **Pass**, tick **Training and release note done**, save, then press **Release**.

## Why it is built this way

- The score is visible arithmetic: expected yearly value plus $40K per point of strategic fit, divided by effort. A stakeholder can argue with an input instead of a black box.
- SOX work is placed before higher-scoring work, because a missed control is not a preference.
- An override is allowed but needs a written reason, and the board shows its cost.
- A language model drafts the criteria and code checks their shape. A draft that fails, or a model that is down, gives a standard template, and the screen says which one you are reading. A person approves before build.

## Technical details

- Python 3.11 and FastAPI (REST API, `/docs`), one static HTML page, no build step.
- State is held in memory, shared by all visitors and reset on restart.
- Tests: pytest covers the capacity limit, SOX ordering, override reasons, the release gate and the check on model drafts.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it the template is used.
- Not included: sign-in, a database, connections to real CRM, CPQ or CLM systems, dependencies between requests.

```sh
docker build -t gtm-board . && docker run -p 8080:8080 gtm-board
```
