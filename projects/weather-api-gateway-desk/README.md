# A gateway desk for a weather forecast API

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://weather-api-gateway-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![C#](https://img.shields.io/badge/C%23-512BD4?logo=dotnet&logoColor=white)](https://learn.microsoft.com/dotnet/csharp/)
[![ASP.NET Core](https://img.shields.io/badge/ASP.NET-Core-512BD4?logo=dotnet&logoColor=white)](https://dotnet.microsoft.com/apps/aspnet)

A company sells weather forecasts through an API. One careless change can cut a customer off, and
one busy client can flood the service. This app decides who gets through and checks each change.

**Live demo: [weather-api-gateway-desk-demo.tanglement.dev](https://weather-api-gateway-desk-demo.tanglement.dev)**

All customers, sites and readings are invented.

![A rate limit alert and the list of recent calls](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/weather-api-gateway-desk/docs/main.webp)

## Try it

The demo is shared by all visitors, so another person can change what you see.

1. On a freshly loaded page, leave the customer on Ridgeline Farms (Starter) and press **Send request**. The answer is 200, with 4 of 5 calls left this minute.
2. Press **Send 10 in a row**. The answers turn to 429 with a retry time, and an alert appears.
3. Choose Observations as the operation and press **Send request**. The answer is 403, because the Starter product does not include it.
4. Press **Remove v1**, then **Check change**. It is blocked and names the affected customers. **Publish** is refused too.
5. Press **Give Starter observations**, then **Publish**. Send the request again and it answers 200.

## What it does

| Part | What it does |
|---|---|
| Call the API as a customer | Sends a request and shows the response |
| Release a gateway change | Edits a copy of the configuration and checks it |
| Watch production | Alerts, counts per customer and recent calls |
| Forecast against radar | Marks a site for review when the recent rain error is high |

## Why it is built this way

- **The rules are data.** Products, keys, versions and limits start from one `gateway.json`. A published change is kept in memory and does not rewrite the file.
- **Permission is checked before the rate limit.** A call outside the plan gets 403 and does not use up the limit.
- **The old version keeps its shape.** While marked deprecated, version 1 sends `Deprecation` and `Sunset` headers. The `dataQuality` field is in the version 2 forecast.

![A blocked release with the affected customers](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/weather-api-gateway-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Page] --> G[Gateway checks]
  G -->|allowed| W[Forecast and observation data]
  G --> T[Telemetry]
  P --> R[Release check]
  R -->|safe| G
```

## Stack

| Layer | Choice |
|---|---|
| Service | C# and ASP.NET Core minimal API |
| Page | HTML, CSS and one script |
| Data | In memory, with sample weather made by code |
| Tests | xUnit |

## Run it

Needs the .NET 8 SDK.

```bash
cd projects/weather-api-gateway-desk
dotnet test tests/WeatherGateway.Tests
dotnet run --project src/WeatherGateway   # http://localhost:5000
```

## Technical details

- **Keys:** calls carry the `Ocp-Apim-Subscription-Key` header. The gateway policies are written in the service, in the role a managed API gateway would play.
- **Review mark:** a site is under review when the mean rain error of the last 6 hours is above 2 mm.
- **Telemetry:** Counts and alerts cover the last 15 minutes of up to 500 stored calls.
- **Documents:** `/openapi/v1.json` and `/openapi/v2.json` come from the published configuration.
- **Not included:** a real gateway product, token sign in, real weather or radar files. The release and reset routes are open because this is a demo.
