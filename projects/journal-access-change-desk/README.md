# Journal Access Change Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://journal-access-change-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![C#](https://img.shields.io/badge/C%23-.NET_8-512BD4)](https://dotnet.microsoft.com/)
[![ASP.NET Core](https://img.shields.io/badge/ASP.NET_Core-512BD4?logo=dotnet&logoColor=white)](https://learn.microsoft.com/aspnet/core/)
[![Azure Blob Storage](https://img.shields.io/badge/Azure-Blob_Storage-0078D4)](https://learn.microsoft.com/azure/storage/blobs/)
[![React](https://img.shields.io/badge/React-TypeScript-3178C6?logo=react&logoColor=white)](https://react.dev/)

For the team that runs a journal site. Libraries pay for access, and in February some of their readers are still turned away. The quick fix often lets in readers nobody pays for. This desk sorts the wrong answers by cause and replays the week before a change goes live.

**Live demo: [journal-access-change-desk-demo.tanglement.dev](https://journal-access-change-desk-demo.tanglement.dev)**

All libraries, journals, networks and agreements are invented.

![Four causes behind 784 wrong refusals](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/journal-access-change-desk/docs/screenshot.png)

## Try it

1. Read the first screen: 6 libraries were turned away 784 times. Under *Raise the grace period to 60 days*, press **Preview**. It helps two libraries, but the desk stops it: 120 unpaid reads get in. A library without a single read this week would open too.
2. Pick **Paid years of Fieldwork Methods Letters vanished** and press **Preview** under *Judge paid years by the issue date*. The rule is right, but too early. The desk says which agreement to load first.
3. Go back to **2 signed agreements never reached the site**. Press **Preview** under *Load the 2 signed agreements*, then **Publish as version 2**. 356 wrong refusals are left.
4. Repeat step 2. Now it is safe to publish.
5. Open **Versions** and press **Preview going back to version 1**. It says what would break again.

## Screens

| Screen | What it does |
|---|---|
| Turned away | Sorts wrong answers by cause, shows one reader's case, offers repairs and previews them. Lists correct refusals too, where you can give more time |
| Check one reader | Explains one support ticket: what the site answers and what the agreement says, step by step |
| Versions | What was published, the reason where one was forced, and the way back |
| Your data | The seven tables as text. Edit or paste your own |

## Why it is built this way

- **Each read gets two answers.** One comes from the access table, one from the signed agreements. The owner of the network says whose reader it is, because the registered range may be the mistake. Limit: if the log names no owner, the registered range has to do.
- **The log alone is not trusted.** A week of reads misses what nobody opened. So a preview also tries each library with each title. It tests one issue for each stretch of dates with the same answer. A test compares this with trying day by day. Limit: it asks as of the last day in the log.
- **Harm needs a reason.** The server works the preview out again and refuses a harmful change without a written reason. Limit: it checks the length of the reason, not its sense.
- **The second publisher is stopped.** A save carries the ETag of the version it was based on. A late one gets a 409 that says what was published first. Limit: loading tables or a reset starts the desk over without this check.
- **The replay is held against the log.** If it gives other answers than the site recorded, the screen says not to trust a preview. Limit: it warns, it does not block.

![The right rule, stopped because a signed agreement has to be loaded first](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/journal-access-change-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React screens, with a copy of the desk] --> A[ASP.NET Core API]
  A --> P[Replay and preview]
  P --> L[What the site does]
  P --> O[What the agreement owes]
  A --> D[Causes and repairs]
  A -->|save if the ETag still matches| S[(Memory or Azure Blob Storage)]
```

## Stack

| Layer | Choice |
|---|---|
| Back end | C#, ASP.NET Core on .NET 8 |
| Front end | React 18, TypeScript, Vite |
| Storage | Azure Blob Storage, or memory when no account is set |
| Azure setup | Bicep: container app, storage account, managed identity |
| Tests | xUnit, Vitest, the Azure Storage emulator |

## Run it

Needs Docker.

```bash
docker build -t journal-access-change-desk .
docker run -p 8080:8080 journal-access-change-desk
# optional: -e BLOB_CONNECTION_STRING=... or -e BLOB_ACCOUNT_URL=... with a managed identity
# the container named in BLOB_CONTAINER (access-desk by default) has to exist
```

## Technical details

- **Rules:** a current agreement opens the collection as it is on the day of reading. After it ends, a library with that clause keeps the issues of its paid years, if the title was in the collection when they came out.
- **Addresses:** IPv4 and IPv6. Private blocks, and blocks wider than /16 (IPv4) or /32 (IPv6), are refused.
- **Privacy:** each browser has its own desk. The demo keeps it in memory and drops it after two idle hours. Your browser holds a copy, which brings it back after a restart, unless the browser blocks storage. Do not paste real reader data.
- **Limits:** 60 libraries, 120 titles, 3,000 log lines, 12 versions, the first among them.
- **Azure:** `infra/main.bicep` compiles, but it has not been deployed. Saves and conflicts are tested against the emulator, managed identity is not.
- **Tests:** the sample week was added up by hand first. Others cover first and last days, twenty saves at once, a restart and a storage outage.
- **Not included:** sign-in, proxy or single sign-on access, limits on simultaneous readers, usage reports, a link to an order system.
