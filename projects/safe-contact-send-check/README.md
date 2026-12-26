# Is it still safe to send?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://safe-contact-send-check-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![C#](https://img.shields.io/badge/C%23-512BD4)](https://learn.microsoft.com/dotnet/csharp/)
[![.NET 8](https://img.shields.io/badge/.NET-8-512BD4?logo=dotnet&logoColor=white)](https://dotnet.microsoft.com/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A young person asks a support service for help. A text, a referral and an email are queued. Then
they write "my foster mom has this phone". This app reads those words before anything leaves,
changes what goes out, to whom and how, and does not send twice when a reply gets lost.

**Live demo: [safe-contact-send-check-demo.tanglement.dev](https://safe-contact-send-check-demo.tanglement.dev)**

All people, places and messages are invented. Nothing is sent.

![Three queued items, held because the young person has written back](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/safe-contact-send-check/docs/screenshot.png)

## Try it

1. Read what Rio wrote and press **Check the queue against this message**. The note moves from text to email. The referral now says "Do not call or text". The update to the caseworker stays here.
2. Press **Send what is cleared**. The note is delivered. The partner took the referral, but its reply got lost, so the referral reads **Not known** and is not sent again.
3. Press **Ask Juniper Row if it arrived**. It has one record, so the referral reads **Delivered**.
4. Under **Or try another message** choose **Changed their mind about the referral** and press **Check the queue against this message**. A correction is queued that takes the referral back.
5. Type your own message as Rio. Or press **Reset sample data**, open **Change the wording**, press **Fill in wording that says too much**, then **Use this wording**, and read why it is refused.

## What it does

| Part | What it does |
|---|---|
| What Rio wrote | Takes a sample or your own message and lists the limits found, each with the words it came from |
| A person has to decide | Shows a sentence the rules failed to read, a sign of danger, or a wish to open a closed channel |
| Waiting to go out | Judges each item now, and shows what was cleared at 18:32 where that differs |
| What each receiver got | Shows the records on the receivers' side, and how often each arrived |
| What happened | Lists reads, decisions, sends and lost replies |

## How the AI is kept honest

- **The model can add a limit but not a permission.** Its quote must be in the message, and a time must be in the quote. The limit: a true quote can still be read wrongly, which holds back too much.
- **An unread sentence holds the queue.** If it mentions contact and no pattern explains it, a person decides. The limit: words outside a fixed list raise no flag. "mrs k picks up whatever comes thru" passes the rules.
- **Tightening is automatic, loosening needs a person.** Whoever holds the phone could have written "text me again". The limit: a first request for email is followed at once.
- **The note is checked for telling words.** A draft that names housing, a caseworker, the partner or a promise is refused, and a model draft falls back to a template. The limit: spaced-out letters pass.
- **Without a model the app still works.** The screen says "No model is connected" or "The model did not answer", and the rules read alone.

![The referral marked Not known, beside the record the partner holds](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/safe-contact-send-check/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page] --> A[ASP.NET Core API]
  A --> R[MessageReader: limits in the words]
  A -. optional .-> M[Model gateway] --> C[ModelCheck]
  R --> D[Desk: judge each item]
  C --> D
  D --> S[(SQLite)]
  D --> O[Outbox: claim, send, note the result]
  O --> P[Simulated receivers]
```

## Stack

| Layer | Choice |
|---|---|
| Page | React 18, TypeScript, Vite |
| API | C#, ASP.NET Core on .NET 8 |
| Data | SQLite, one row per visitor, changed inside a write transaction |
| AI | A chat completions address in `LLM_GATEWAY_URL`, if one is set |
| Tests | xUnit, Vitest |
| Container | Docker |

## Run it

Needs the .NET 8 SDK and Node 22.

```bash
cd projects/safe-contact-send-check/web
npm ci
npm run build
npm test
cd ..
dotnet test tests/SafeContact.Tests
PORT=8080 dotnet run --project src/SafeContact
```

Then open http://localhost:8080. For a model, set `LLM_GATEWAY_URL`, `LLM_MODEL` and `LLM_API_KEY` first.

## Technical details

- **Sending:** an item is judged and claimed in one transaction, then sent. A lost reply is marked not known. So is a claim with no result after 30 seconds. A message that arrives after the claim is too late for that item.
- **Corrections:** when the partner holds a phone number or a field that is no longer right, a correction is queued. Held items do not stop it.
- **Hours:** texts go from 08:00 to 21:00 on the desk's clock, or in the narrower hours the young person set. You move the clock.
- **Privacy:** a model gets the message with phone numbers and email addresses masked, and none of the profile. Names are not masked. Request logging is off. **Reset sample data** deletes your message. Otherwise it goes after 12 idle hours, at the next new visitor or restart.
- **Tests:** `ReaderTests.cs` holds messages labelled by hand. Others cover a restart during a send and 20 presses at once.
- **Not included:** sign-in, staff roles, real providers, languages other than English, and the legal duties to report danger.
