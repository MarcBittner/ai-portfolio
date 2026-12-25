# Packaging vendor updates with an agent

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://update-packaging-agent-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![C#](https://img.shields.io/badge/C%23-512BD4?logo=dotnet&logoColor=white)](https://learn.microsoft.com/dotnet/csharp/)
[![ASP.NET Core](https://img.shields.io/badge/ASP.NET-Core-512BD4)](https://dotnet.microsoft.com)
[![Semantic Kernel](https://img.shields.io/badge/Semantic-Kernel-5C2D91)](https://learn.microsoft.com/semantic-kernel/)
[![LiteDB](https://img.shields.io/badge/LiteDB-embedded-333333)](https://www.litedb.org/)

When a software maker ships a new version, an IT team needs a command that installs it quietly
and a rule that tells whether a computer has it. This app drafts both from the release note and
similar apps, tests them on a pretend computer, tries repairs and waits for a person.

**Live demo: [update-packaging-agent-demo.tanglement.dev](https://update-packaging-agent-demo.tanglement.dev)**

The vendors, apps and computers are invented.

![A release packaged, with the repair shown](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/update-packaging-agent/docs/main.webp)

## Try it

1. Press **Reset demo**, then **Package it** next to Kestrel Sync. The first detection rule fails, the agent switches to a file rule, and the test passes.
2. Press **Package it** next to Kestrel Vault. It passes, using the lesson shown under **Agent memory**.
3. Press **Package it** next to Slate Board. A line in the note that orders the agent about is shown as removed. Type a name in **Your name**, pick **ConfigMgr** and press **Approve and publish**.
4. Press **Package it** next to Fernway CAD Viewer. The installer type is unknown, so it reads Needs an engineer.
5. Press **Run the eval**. Copying the closest app without a test publishes 9 broken packages of 24.

## What it does

| Part | What it does |
|---|---|
| New vendor releases | Lists releases with their state and a button to package each |
| Agent memory | Shows lessons learned about detection rules |
| Packaged catalog | Lists the starting apps the agent borrows install switches from |
| Run detail | Shows each step and who chose it, plus the command, rule and checks when a package exists |

The switch **Let a language model choose each step** lets a small model pick the tools.

## How the AI is kept honest

- **Approval opens after a sandbox pass.** The API turns down an approve request for a package that is not waiting for approval. The limit: the sandbox is a simulation, not a real computer.
- **The model picks a tool and code checks it.** A tool the model names runs when its condition holds, and if the condition fails the fixed rules choose instead. The limit: some malformed replies fail the request.
- **The model is told the state, not the note.** It receives the tool list and one sentence saying what is true now. The limit: it cannot use anything the note says to decide better.
- **Some orders hidden in a note are cut out.** A line of body text that matches a short list of phrases is removed and shown to you. The limit: other wording gets through.
- **Memory is narrow.** It keeps, for a vendor and installer type, the kind of detection rule that worked after a failure. The limit: a reset or restart clears it.

![The eval table comparing the approaches](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/update-packaging-agent/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Web page] --> A[Minimal API]
  A --> G[Agent loop]
  G --> N[Planner: rules or model]
  G --> T[Tools as a Semantic Kernel plugin]
  T --> S[Sandbox]
  T --> D[(LiteDB in memory)]
  P -->|named approval| A
```

## Stack

| Layer | Choice |
|---|---|
| Language | C# on .NET 8 |
| Web | ASP.NET Core minimal API |
| Agent tools | Semantic Kernel plugin |
| Data | LiteDB, held in memory |
| Page | One static HTML file with its own script |
| Packaging | Dockerfile |

## Run it

You need the .NET 8 SDK. From this folder:

```sh
dotnet test tests/Packager.Tests
PORT=8080 dotnet run --project src/Packager.Api
```

Then open http://localhost:8080.

## Technical details

- **Similar apps.** They are found with hashed word and character vectors and cosine similarity. This is not a learned embedding model.
- **The model.** `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it the rules plan each step.
- **State.** Visitors of the live demo share the catalog and memory.
- **Privacy.** No sign-in. The approver's name is typed and held in memory.
- **Tests.** xUnit tests cover the detection rule and running process repairs, the removed line, the unknown installer, the eval, a model that tries to skip the test, and approval.
- **Eval limits.** The 24 releases are generated by this project, so the score does not show how it does on real vendors.
- **Not included.** Real installers, real computers and publishing to any console.
