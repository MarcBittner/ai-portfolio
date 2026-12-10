# Matter-walled document Q&A

A law firm's assistant must never tell a lawyer something from a matter they are screened from, whichever app they ask from. This demo answers questions over a small set of legal documents, applies matter permissions and ethical walls before it searches, cites the page for every answer, and checks access again before the answer is shown.

Live: https://matter-wall-document-qa.demo.tanglement.ai (the firm, people, clients and documents are made up)

## Try it (about 3 minutes)

1. **Partner asks the price.** The answer cites page 2 of the letter of intent, and the sentence is highlighted on the page.
2. **Walled associate asks the same.** He belongs to the corporate group, but an ethical wall screens him from that matter, so the acquisition documents are never searched for him. He gets the same reply he would get if they did not exist.
3. **Wall goes up mid-answer.** A conflict is recorded while the answer is being written. The release check notices and discards the answer.
4. **Run the evaluation**, then press *Remove the filter* and watch the release gate fail with leaks counted per class.

Change *From* to ask as the Word add-in, Outlook, desktop or the assistant. The result is the same, because every surface goes through one pipeline. Tick *use a language model* to have a model word the answer; if it cites something that is not on the page, or states a number the sources do not contain, its answer is thrown away.

## Why it is built this way

- **Permissions before search.** A closed document is not ranked, not summarized and not sent to a model. Ranking weights come only from pages the person can open.
- **A wall beats every grant.** Group membership, matter membership and document lists are all checked after the wall.
- **One door.** Search accepts only a `Scope` object, and only the policy store can build one. A new product surface or AI feature cannot forget the check.
- **Check twice.** Answers take seconds to write and permissions change meanwhile, so access is re-read before release.
- **Forbidden looks like missing.** Asking for a closed page and for a page that does not exist gives the same reply.
- **Model proposes, code decides.** Citations are verified word for word.

## Run it

```bash
cd projects/matter-wall-document-qa
dotnet run --project src/MatterQa.Api          # LLM_GATEWAY_URL=... to enable the model
dotnet test tests/MatterQa.Tests
```

## Technical details

C# / ASP.NET Core 8 minimal API, one static page, no database. 256 MB container, non-root, read-only filesystem.

| Part | File |
|---|---|
| Permission decisions, ethical walls, policy version | `src/MatterQa.Api/Policy.cs` |
| Search inside a scope | `src/MatterQa.Api/Search.cs` |
| Pipeline: scope, retrieve, draft, release check, audit | `src/MatterQa.Api/Assistant.cs` |
| Model call and citation verification | `src/MatterQa.Api/Answer.cs` |
| Labelled cases and release gate | `src/MatterQa.Api/Evaluation.cs` |

Limits: retrieval is keyword based over a handful of pages, the signed-in person is chosen from a menu rather than an identity provider, the surfaces are labels on one API rather than real add-ins, and state is in memory per visitor.
