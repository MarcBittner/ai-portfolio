# Patient-free lab bug repro

[![Live demo](https://img.shields.io/badge/live-demo-0b6262)](https://patient-free-lab-bug-repro-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![C# on .NET 8](https://img.shields.io/badge/C%23-.NET_8-512BD4)](https://dotnet.microsoft.com/)
[![ASP.NET Core Razor Pages](https://img.shields.io/badge/ASP.NET_Core-Razor_Pages-0b6262)](https://learn.microsoft.com/aspnet/core/razor-pages/)

A clinic's software fails on one lab result. A coding agent could look for the cause, but the message names a patient and may not leave the clinic. With placeholders instead of the patient, the bug can be gone.
This page builds a stand-in message that keeps as little as it can and still fails at the same line. It goes out only when none of the patient's words are found in it.

**Live demo: [patient-free-lab-bug-repro-demo.tanglement.dev](https://patient-free-lab-bug-repro-demo.tanglement.dev)**

All patients, results and ranges are invented.

![A lab message with the patient marked on the left, and the message with placeholders that hides the bug on the right](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/patient-free-lab-bug-repro/docs/screenshot.png)

## Try it

1. Open the page. The ticket **Tube label not printed** is open. On the right it says **Placeholders hide the bug**: with TEST as the name, the intake files the message.
2. Press **Build a stand-in that still fails**. The page finds what matters: a family name of 21 characters and a given name of 11. Below is the report, with a test that fails now.
3. Press **Ask for a diagnosis**, then **Try the prepared fix on the real message**. The real result is filed, and the change is shown line by line.
4. Press **Night result rejected**, then **Build a stand-in that still fails**. This bug needs a part of a real date, the night when the clocks go forward. The gate stays closed until you press **Sign as privacy reviewer**.
5. Open **Edit this message, or paste another one**, change it, and press **Check this message**.

## What it does

| Part | What it does |
| --- | --- |
| Stays in the clinic | Shows the message, the error and the failing line. Marks what is replaced. |
| Goes to the agent | Shows the stand-in, the gate and the report. |
| The gate | Compares the two failures, looks for words of the patient, and lists what had to stay. |
| High value filed as normal | No error here: the lab flagged a value, the intake did not. |
| API | `POST /api/handoff` is the same gate for a pipeline. `/swagger` describes it. |

## How the AI is kept honest

- **The model gets the report, not the message.** The request holds the report shown on the page and the source of `Intake.cs`. The error text in it comes from running the stand-in, so a name in the real error cannot slip through.
- **A field nobody thought of is replaced.** The list in `StandIn.cs` names the fields that stay. The limit: a name in one of those fields is found only when it also stands in a replaced field, and words under three letters are not looked for. A phone number or a birth date written with other signs is found.
- **The least is kept, one value at a time.** Each value goes down to the plainest form that still fails with the same error, method and line. The limit: only the forms in the code are tried. If none fails, nothing goes out.
- **A person signs for dates.** Under safe harbor only the year of a real date may go out. When the failure needs more, the gate asks first.
- **The model's answer is checked.** The line it names has to be in the failing method. If not, or without a model, fixed rules answer. Whether the cause is right, a person has to judge.

![The gate closed for a night when the clocks went forward, waiting for a signature](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/patient-free-lab-bug-repro/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  Page[Razor page or API] --> Handoff[Handoff: search and gate]
  Handoff --> StandIn[StandIn: what stays, what is replaced, in which forms]
  Handoff --> Outcome[Outcome: runs a message, names error, method, line]
  Outcome --> Intake[Intake with five bugs]
  Outcome --> Fixed[FixedIntake]
  Handoff -->|report| Agent[Agent: model or fixed rules]
  Agent -.-> Model[Model, optional]
```

## Stack

| Layer | Choice |
| --- | --- |
| Language | C# on .NET 8 |
| Web | ASP.NET Core with Razor Pages |
| API description | Swashbuckle |
| Page | HTML, CSS and a small script |
| Tests | xUnit |

## Run it

Needs Docker.

```bash
git clone https://github.com/MarcBittner/ai-portfolio
cd ai-portfolio/projects/patient-free-lab-bug-repro
docker build -t lab-repro .
docker run --rm -p 8080:8080 lab-repro
```

Open http://localhost:8080. For a model, set `LLM_GATEWAY_URL` to an address that answers `/v1/chat/completions`. `LLM_API_KEY` and `LLM_MODEL` are optional. With the .NET 8 SDK, `dotnet test tests/SafeRepro.Tests` runs the tests.

## Technical details

- **Privacy:** the server works out each page from the message in the form and stores nothing. Back and reload keep your steps. Do not paste a real patient.
- **Messages:** HL7 v2 with one patient, up to 8000 characters and 400 values that could name a patient.
- **Not replaced:** sex, test, numeric value, unit, range, flag, and the names of the lab and the clinic.
- **Flags:** the lab's HH and LL are compared as H and L.
- **The fix** was written in advance for the five tickets. Other failures get a report only. No code from a model is run.
- **Not included:** a database, sign-in for the reviewer, a log of signatures, and legal advice.
