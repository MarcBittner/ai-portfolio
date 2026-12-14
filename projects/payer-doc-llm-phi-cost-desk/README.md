# Payer document desk: scrub, route, audit

Health-plan documents (prior-auth requests, denial appeals, eligibility checks, member messages) carry patient identifiers, and the AI tooling that reads them has a cost per call. This C# service prepares each document for an LLM: it replaces identifiers with tokens first, **fails closed** if any survives, sends the document to the cheapest model tier that can do the job, rejects a model reply that leaks an identifier or invents a billing code, and writes an audit row that contains no PHI.

**Live demo:** https://payer-doc-llm-phi-cost-desk.demo.tanglement.ai (all patients and plans are made up)

## Why this fits a C#/.NET AI engineer role on health-insurance tooling

- **C#/.NET.** ASP.NET Core 8 minimal API, xUnit tests, one container.
- **LLM API tradeoffs and cost.** Three tiers with an illustrative price list; each document gets the smallest tier that fits and the page shows the cost against sending everything to the large model (about half saved on the six sample documents).
- **Security and privacy first.** Identifiers (SSN, member ID, MRN, DOB, phone, email, names) never reach the model; a second scan fails closed; the audit row keeps only a hash, tier, token count and redaction count.
- **Ill-posed, regulated input.** Free text in, a checkable result out: the model reply is rejected if it contains an identifier pattern or a code that is not in the source document, and the service falls back to a deterministic summary.
- **Maintainability.** Rules are a short, readable table in `Core.cs` that a client's technical staff can review; no database or vendor SDK to keep alive.

## Try it (about 3 minutes)

1. Open the page and pick the denial appeal (d3). The SSN, member ID, names and email are highlighted, and the model-facing text shows tokens instead.
2. Read the route: only the appeal needs the large tier; the eligibility check goes to the small one.
3. Press "Ask a real model" to send the scrubbed text to the shared free gateway; the page says whether the reply was accepted or rejected.
4. Press "Run all six documents" for the batch cost against an all-large baseline.
5. Paste your own invented text with `Patient: First Last` and a member ID like `WHP12345678`.

## Technical details

- C# 12, ASP.NET Core 8, plain HTML front end, in memory, about 256 MB.
- `Core.cs`: scrubber, leak check, router, cost model, reply verifier, audit row. `Gateway.cs`: optional client for the shared LLM gateway (`LLM_GATEWAY_URL`).
- Endpoints: `GET /health`, `/api/config`, `/api/docs`, `/api/batch`, `POST /api/process`.
- Run: `dotnet run --project src/PayerDoc.Api`. Tests: `dotnet test tests/PayerDoc.Tests` (8 tests: no identifier survives in any sample, routing, reply rejection, nothing identifying in the model prompt).
- Pattern scrubbing is a floor, not de-identification: a real deployment adds a clinical NER pass and a BAA with the model provider.
