# Security roadmap and findings desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://security-roadmap-findings-desk-demo.tanglement.dev

![Open findings, the funded roadmap and coverage by capability](docs/screenshot.png)

The person who leads security engineering for a school sign-on and rostering service has to decide what to fund this quarter, prove that penetration-test findings are really fixed, and use AI help without handing it student data or the final say. This demo does those three things on one page. The service, people, findings and data are all invented.

## Try it

1. Press **Reset sample data**. There are 7 open findings and 3 are past their deadline. The blue summary says how far 24 engineer-weeks go and what to ask leadership for.
2. Move the **Engineer-weeks available** slider to 40. Deferred investments become funded and the summary changes to say every open finding is covered.
3. Click the **PT-101** row and press **Draft triage with AI**. You see exactly what was sent, with the email and session token removed, then the proposal and three checks. Choose a name in **Reviewer** and press **Accept proposal**. If a check failed (a small model often rates a finding too low), it is refused until you write a note.
4. With PT-101 still selected, choose **S. Haddad** in **Owner** and press **Assign owner**, then **Fix shipped**. Choose **S. Haddad** in **Retest by** and press **Retest passed**: refused. Choose **External tester** and press it again: the finding is verified closed.
5. Click **PT-103**. Choose **Security director** in **Risk decision by**, type a reason of at least 15 characters and press **Accept risk for 60 days**: refused. Choose **VP Engineering** and press it again: accepted, with an end date.

## Why it is built this way

- The roadmap is computed from open findings, so money follows exposure and a closed finding stops asking for funding. The points and the greedy ranking are simple on purpose, so a leader can explain them.
- A fix is not closure. A finding closes only when someone other than the person who fixed it has retested it.
- Engineering recommends and a business owner accepts risk. Acceptance needs a reason, ends within 90 days and is not allowed for critical findings.
- The model only proposes. Personal data and secrets are removed first, code checks that the quoted evidence exists and the severity was not quietly lowered, and a named person decides.

## Technical details

- Python 3.11 and FastAPI (`/docs`), one HTML page with no build step.
- `core.py` holds the workflow rules and the roadmap ranking, `triage.py` the redaction, the model call and the checks, `data.py` the invented findings and investments.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it, or if it fails, a written playbook answers and the page says so.
- Tests cover the ranking under different capacity, closure and risk rules, redaction, and a model reply that lowers severity and invents evidence.
- Not included: sign-in (names are picked from lists), a database (state is in memory, shared by visitors and reset on restart), real scanner or ticket imports. Redaction is pattern-based and would miss a name written in free text.

```sh
docker build -t security-desk . && docker run -p 8080:8080 security-desk
```
