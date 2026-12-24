# Store Release Preflight

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://store-release-preflight-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![C#](https://img.shields.io/badge/C%23-512BD4)](https://learn.microsoft.com/dotnet/csharp/)
[![.NET 8](https://img.shields.io/badge/.NET-8-512BD4?logo=dotnet&logoColor=white)](https://dotnet.microsoft.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A restaurant software team is about to send a new version to the registers, kiosks and kitchen
screens in its stores. This page says which devices would fail, and why, before anything ships.
It also helps with the support tickets a bad release leaves behind.

**Live demo: [store-release-preflight-demo.tanglement.dev](https://store-release-preflight-demo.tanglement.dev)**

The stores, devices, logs and tickets are invented.

![Twelve of 17 devices would fail, what would break, and the fixes](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/store-release-preflight/docs/main.webp)

## Try it

1. Press **Reset sample data**. The top line says 12 of 17 devices would fail, and the list under **If this release ships tonight** says what would break in the stores.
2. Under **Support escalations**, press the button that reads "Diagnose T-311". You see the likely cause, the evidence, the next steps, and a reply for the support team.
3. Press the button that reads "Deploy kitchen-router 3.2 (now 3.1)". The count drops to 5, and the open diagnosis changes to match.
4. Press "Add missing setting to store 104", then the same for store 106. The count drops to 3.
5. Press **Build rollout plan**. The runbook names a pilot store, then the rest, and holds back the last three devices with the reason for each.

## What it does

| Part | What it does |
|---|---|
| Verdict counts | How many devices will fail, are at risk, or are ready |
| If this release ships tonight | What would break, on how many devices and in how many stores, with a button for each service upgrade and missing setting. Low disk space and an old Windows build have none |
| Devices | Every device with its app, Windows version, verdict and reasons, and a filter |
| Rollout plan and runbook | Services first, then the pilot, then the fleet, the devices held back, and when to roll back |
| Support escalations | Three tickets, each with a diagnosis on request |

## Why it is built this way

- **Nobody types a verdict.** It is worked out from the device, the store's settings and the service versions that are running, so a fix shows at once.
- **Services go before devices.** A new app that meets an old service fails in front of a guest. Every plan lists the service upgrades first.
- **A failing device never ships.** The plan leaves it out of every wave and says why. A test checks this.
- **A diagnosis shows its evidence.** Fixed rules read the ticket's log and the device's current state, with no language model, so the same facts give the same answer. If no rule fits, it says so and asks for a memory dump.
- **Windows past its support date is a warning.** The device counts as at risk but still goes into the rollout plan, and the plan does not mark it. The reason is in the **Devices** list. A Windows build below the release's minimum does hold the device back.

![The rollout plan after the fixes: a pilot store, the fleet, and three devices held back](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/store-release-preflight/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[ASP.NET Core API]
  A --> D[(SQLite: devices, services, settings)]
  D --> R[Release rules]
  R --> V[Verdicts and forecast] --> B
  R --> P[Rollout plan] --> B
  T[Ticket logs] --> G[Diagnosis rules] --> B
  D --> G
```

## Stack

| Layer | Choice |
|---|---|
| Server | C# on .NET 8, ASP.NET Core minimal API |
| Data | SQLite, with parameterised SQL |
| Page | One HTML file with its script inline |
| Tests | xUnit |

## Run it

Needs the .NET 8 SDK. Run from this folder.

```bash
dotnet test tests/Preflight.Tests
PORT=8080 dotnet run --project src/Preflight.Api   # http://localhost:8080
```

## Technical details

- **What fails a device:** a Windows build below the minimum, a service that is too old, a missing store setting, or less than 600 MB free.
- **Nothing real is deployed:** the buttons change the sample data only.
- **Windows support dates:** typed in from the vendor's lifecycle pages. Paid extended updates are not counted. The page checks them against one fixed date, shown in the top line.
- **Data:** 17 devices in six stores. The database is rebuilt at every start, and all visitors share it. No personal data is asked for.
- **Tests:** version numbers compared as numbers, each reason to fail, the fixes and the reset, unknown names, the rollout plan, and the diagnoses before and after a fix.
- **Not included:** sign-in, software on the devices themselves, and live monitoring.
