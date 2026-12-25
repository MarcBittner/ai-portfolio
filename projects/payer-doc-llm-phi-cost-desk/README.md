# Health-plan documents, masked before an AI reads them

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://payer-doc-llm-phi-cost-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![C#](https://img.shields.io/badge/C%23-239120)
![ASP.NET Core](https://img.shields.io/badge/ASP.NET_Core-512BD4?logo=dotnet&logoColor=white)
![.NET 8](https://img.shields.io/badge/.NET-8-512BD4)
![xUnit](https://img.shields.io/badge/tests-xUnit-555555)

Health plan documents carry patient details, and each AI call costs money. This app swaps the details it recognises for placeholders, picks a model
size mostly by document kind, and compares its estimated cost with the large model's.

**Live demo: [payer-doc-llm-phi-cost-desk.demo.tanglement.ai](https://payer-doc-llm-phi-cost-desk.demo.tanglement.ai)**

All data is invented.

![A denial appeal with identifiers highlighted and the masked text below](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/payer-doc-llm-phi-cost-desk/docs/main.webp)

## Try it

1. Under "1. Pick a document", press **Denial appeal letter**. The names, social security number, member ID and email are highlighted. Under **What the model is allowed to see**, placeholders such as "[NAME_1]" stand in their place. The route is the large tier.
2. Press **Eligibility check**. The route is now the small tier.
3. Press **Run all six documents**. A table compares each document's cost with the large model's. The total saving reads 54.6%.
4. In the box under **Or paste text**, type "Patient: Jane Roe, SSN 123456789" and press **Process**. The name is masked. The number is not, because it has no dashes.
5. Press **Denial appeal letter** again, then **Ask a real model (shared free gateway) and check its reply**. The summary heading says where the text came from.

## What it does

| Part | What it does |
|---|---|
| Pick a document | Loads one of six sample documents |
| Or paste text | Processes your own invented text, up to 4000 characters |
| Route | Shows the tier, the reason, tokens and cost, unless the text is blocked |
| Summary | Shows a rule-built summary, a model reply that passed the checks, or a block notice |
| Audit row | Shows a short hash, any tier, token count and redaction count |
| Batch: what routing saves | Totals the six samples against an all-large baseline |

## How the AI is kept honest

A model is optional. It gets the masked text and is asked for two sentences at most.

- **Recognised identifiers are swapped out before the model call.** Patterns in `Core.cs` cover certain shapes of social security number, member ID, record number, birth date, phone, email and name. The limit: other shapes pass, such as a social security number without dashes, a lowercase member ID, a name with no label before it, or a street address.
- **The tier comes from fixed rules.** Eligibility checks and member messages go small. Appeals go large, as do prior-authorization requests over 200 tokens by the router's estimate. Other documents go to the middle tier. The limit: text pasted on the page is treated as a claim note, whatever it says.
- **A reply is checked before it is shown.** It is dropped if it matches an identifier pattern, or has a code, as `Core.cs` reads it, missing from the sent text. The limit: codes are read only when written like "CPT 72148" or "ICD-10 M54.16", and a plain name passes.
- **There is a summary without a model.** If the masked text passes a second identifier check, it is the document kind, that text up to the first full stop, and the codes found. The limit: a model reply with an empty list of choices causes a server error, and the page does not update.
- **The audit row leaves out the document text.** It holds a hash of the text before masking, any tier picked, a token count, the redaction count and a leak flag. The limit: it is returned to the page and not stored anywhere.

![The cost of the sample documents, routed against all-large](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/payer-doc-llm-phi-cost-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] -->|document or pasted text| A[ASP.NET Core API]
  A --> S[Mask identifiers]
  S --> R[Pick tier and estimate cost]
  R -.masked text, optional.-> M[Chat completions endpoint]
  M -.reply.-> V[Reply check]
```

## Stack

| Layer | Choice |
|---|---|
| Server | C# on ASP.NET Core, .NET 8 |
| Page | One HTML file with its script inline |
| Data | Documents and prices in `Core.cs`, no database |
| Model | A chat completions endpoint, used if set |
| Tests | xUnit |

## Run it

Needs the .NET 8 SDK. Then open http://localhost:8080.

```bash
cd projects/payer-doc-llm-phi-cost-desk
dotnet test tests/PayerDoc.Tests
dotnet run --project src/PayerDoc.Api --urls http://localhost:8080
```

To try a model, set `LLM_GATEWAY_URL` to the address of an endpoint that serves
`/v1/chat/completions`. The app sends it no API key and no model name. Without it,
step 5 reports that the model is unavailable.

## Technical details

- **Privacy:** there is no sign-in. The original text travels to this server, and the reply to the page includes the identifiers it found. With a model call, the caller's forwarded address is sent along if a proxy supplied one. Use invented data only.
- **Cost figures:** tokens are estimated from text length, output size is fixed per tier, and the price list in `Core.cs` is made up.
- **Data:** six documents, fixed in code.
- **Endpoints:** `GET /health`, `/api/config`, `/api/docs`, `/api/batch` and `POST /api/process`.
- **Tests:** they cover masking of the samples, two tier choices, reply rejection, the model prompt and some HTTP routes.
- **Not included:** clinical name recognition, storage of audit rows, real model prices. Masking is not de-identification.
