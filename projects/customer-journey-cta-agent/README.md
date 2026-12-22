# customer-journey-cta-agent

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://journey-cta-agent-demo.tanglement.dev

![accounts list and an agent run with a proposed Risk Call to Action](docs/screenshot.png)

A customer success team keeps its picture of each customer in five places: CRM, support, training, the success platform and the onboarding tool. This demo joins them into one account view. An agent reads it, proposes the next Call to Action and shows the records behind it. A person approves before anything is sent to Gainsight or Salesforce. All data is invented, and both systems are stand-ins inside the app.

## Try it

1. Press **Reset sample data**. Six accounts appear, soonest renewal first. **Harbor Point Clinics** is marked *stale*.
2. Press **Run agent** on **Juniper Dental Partners**. You see each source it read and a High priority *Risk* CTA with record ids.
3. Tick **Simulate Salesforce outage** and press **Approve and send**. The Gainsight CTA is sent and the Salesforce Task is not. Press **Retry**: only the Task is sent.
4. Press **Run agent** on **Harbor Point Clinics**. It is held because its health score is 8 days old. Press **Re-sync Gainsight** to get an *Adoption* CTA.
5. Press **Run agent** on **Northwind Logistics**. It also reads the onboarding plan and proposes an *Onboarding* CTA for the stuck step.

## Why it is built this way

- Rules choose the action, not a language model. A CTA lands on a person's list, so the same records must give the same answer and the reason must be checkable.
- Old data stops the run. A health score more than 48 hours old proposes nothing, because acting on it is worse than waiting.
- A record that matches no account is quarantined and listed. Guessing the owner would put one customer's case on another's account.
- Each CTA has a key made from the account, type and evidence, and each target is written once. A retry after a failure cannot create a duplicate.

## Technical details

- Python 3.11 and FastAPI (`/docs` lists the API). SQLite in memory holds accounts, source records, quarantine, CTAs and deliveries. One HTML page with plain JavaScript.
- `sources.py` returns five extracts with different field names. `pipeline.py` matches them by Salesforce id or web domain. `agent.py` picks which sources to read from what it has found so far.
- With `LLM_GATEWAY_URL` set to an OpenAI-compatible endpoint, a model rewords the CTA summary. Email addresses are removed first, and text with a new number or an address is replaced by the template. The screen says which one wrote each summary.
- Tests cover quarantine and repeat sync, each CTA type, the stale data hold, retry after a partial failure, dismissal and the model text checks.
- Not included: real Gainsight, Salesforce or onboarding connectors, sign-in, lasting storage. Visitors share one copy of the data.

```sh
docker build -t journey-cta . && docker run -p 8080:8080 journey-cta
```
