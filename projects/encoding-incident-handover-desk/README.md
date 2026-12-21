# Encoding incident handover desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/encoding-incident-handover-desk-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/encoding-incident-handover-desk-ci.yml)
![Java 21](https://img.shields.io/badge/java-21-blue)

Video encoding customers do not stop streaming when the team that owns the encoder goes home. This desk shows how one engineer on the customer's time zone handles that gap: decide fast which incidents get fixed on the spot and which ones need the encoding engineers, hand over cleanly in writing, and turn the repeat failures into next sprint's tickets.

Live demo: https://encoding-incident-handover-desk.demo.tanglement.ai

## Try it (three minutes)

1. In **Triage queue**, click INC-2041 (a live event whose encoder keeps crashing) and INC-2043 (a customer storage permission). The first is escalated, the second is resolved, and each shows the evidence behind the call and a ready reply to the customer.
2. Click INC-2042. The same pixel-format failure is on two accounts, so it is treated as a product defect, not a customer mistake.
3. Open **Handover note**: the message the other time zone reads first, grouped by what needs an engineer, what is waiting on the customer, and what is closed.
4. Open **Field learnings**: failure causes ranked by how many accounts they hit and how much they cost, each with a sprint ticket and an acceptance check.
5. Open **Add your own incident**, change the error code, tier or minutes open, and watch the decision change.

The decisions are rule-based and every call lists its reasons. No model is involved, so the answers are the same every time.

## Technical details

- Java 21, no framework and no dependencies: `com.sun.net.httpserver` serves a JSON API and one static page.
- `Triage` holds the known-cause table and the escalate-or-resolve rules: product-side causes escalate, unknown causes escalate on enterprise accounts and are watched on small ones, customer-side causes escalate when viewers were hit for 30+ minutes or when the same code shows up on two or more accounts.
- `Report` builds the handover note and ranks causes by tier-weighted incident count, doubled when viewers were affected.
- Endpoints: `GET /api/incidents`, `GET /api/triage/{id}`, `POST /api/submit` (form fields), `GET /api/handover`, `GET /api/learnings`, `GET /health`.
- `TriageTest` runs during the Docker build and in CI; a failing check stops the image build.
- Container runs with a 96 MB heap.
