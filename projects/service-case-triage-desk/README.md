# service-case-triage-desk

[![projects-ci](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

A case desk for a service team, shaped like Salesforce Service Cloud. A request comes in through a REST API, validation rules check it, an AI suggests a category, priority and reply, a person reviews the suggestion, and ordered routing rules put the case in the right queue.

The AI never acts alone. Card numbers, phone numbers, emails and SSNs are masked before any text goes to a model. The model's answer is checked against the allowed picklists, and if the model is down or answers with nonsense the desk says so and shows the rule-based result for a person to review. Text inside a request that tries to instruct the AI is flagged and ignored.

Everything is fictional and runs in memory: four sample requests, two API clients, one set of rules.

**Live:** https://service-case-triage-desk-demo.tanglement.ai (synthetic data only; model text uses the shared free gateway when it is configured and is labelled with the tier that answered).

## Try this (about three minutes)

1. The page already holds a token from the `portal-intake` client (OAuth client credentials). Press **Try a wrong secret** to see the rejection.
2. Press **1 Billing question**. The request and the API response show on the page. The case lands in Triage with a suggestion: billing question, the email address masked before the model saw it. Press **Accept suggestion**: the routing rule R4 places it in the Billing Desk.
3. Press **2 Urgent, needs a matter number**. The API answers 400 with validation rule VR5 (High and Urgent cases need a matter number), in the same error shape Salesforce uses.
4. Press **3 Planted instruction**. The text tells the AI to close the case; the suggestion is flagged and the instruction has no effect.
5. Choose **simulate model timeout**, then press **1 Billing question** again. The page shows the error in plain words and the rule-based result, marked for review.
6. Press **Get read-only token**, then submit a case: 403, the token lacks the create scope. Press **Submit with no token**: 401.
7. Read the audit chain and the eval line at the bottom of the page.

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page, no database. This is a stand-in for the Salesforce platform, which cannot be hosted for free: validation rules, routing and the REST API follow Salesforce shapes (`/services/oauth2/token`, `/services/data/v60.0/sobjects/Case`, `/query`, error bodies with `errorCode`, `message`, `fields`), so the same logic maps to Apex triggers, Flow and a Connected App.
- **Validation rules (`rules.py`):** VR1 to VR5 as data returned together, like a declarative rule set.
- **Routing (`rules.py`):** an ordered table, first match wins, default queue Triage. Cases are routed only after review, so a wrong AI suggestion never moves a case.
- **OAuth (`oauth.py`):** client-credentials grant, HMAC-signed bearer token with scopes (`case:create`, `case:read`) and a 15 minute lifetime; 401 for a missing, tampered or expired token, 403 for a missing scope. Demo secrets are public on purpose.
- **AI triage (`ai.py`, `llm.py`):** redaction first, then a model call through the shared gateway that must return JSON; category and priority are validated against the picklists. Low confidence, Urgent, complaints, model errors and planted instructions each add a review reason. Without a gateway the rule-based classifier answers and the page says so.
- **Audit (`desk.py`):** each create, rejection and review is a hash-chained entry.
- **Eval (`evaluate.py`):** 10 hand-written snippets scoring the rule-based classifier only (`./run.sh eval`, gate 0.9). The set is small and written by the author, so 1.0 means no known regressions, not coverage.
- **Tests:** validation rules, routing order, redaction, token scopes, expiry and tampering, picklist validation of model output, redaction of the model prompt, failure fallbacks, the review step and the API.
- **Run:** `./run.sh setup`, `./run.sh serve`, `./run.sh test`.
