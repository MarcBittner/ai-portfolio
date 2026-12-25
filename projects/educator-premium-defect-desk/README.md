# Insurance quote defect desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://educator-premium-defect-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![C#](https://img.shields.io/badge/C%23-239120)
![.NET 8](https://img.shields.io/badge/.NET-8-512BD4)
![ASP.NET Core](https://img.shields.io/badge/ASP.NET_Core-512BD4)

A team that runs a car insurance quote system gets reports like "the quote page crashed" or
"my monthly payments are short". Each one has to be reproduced, fixed to match the agreed rule
and tested before release. This demo walks three such faults in a quote service for school staff.

**Live demo: [educator-premium-defect-desk-demo.tanglement.dev](https://educator-premium-defect-desk-demo.tanglement.dev)**

All people, rules, prices and logs are invented.

![The defect desk after a quote request that failed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/educator-premium-defect-desk/docs/main.webp)

## Try it

1. INC-2041, a quote for a policy starting 29 February, is already open. Press **Send quote request**. You see HTTP 500 and the error in the log.
2. Leave **Quick patch** selected and press **Run unit tests**. The 29 February test passes and the other three dates fail.
3. Press **Release patch**. It answers that the release is blocked because 3 of 4 unit tests fail.
4. Select **Design patch**, press **Run unit tests** (4 of 4 pass), then **Release patch**. A stand-up note appears.
5. Press **Send quote request** again. You see HTTP 200 and a renewal date of 2029-02-28.

The other two faults in the **Open defects** list use the same three parts, with different results.

## What it does

| Part | What it does |
|---|---|
| Open defects | The three faults: a leap day renewal, monthly payments that do not add up, and a missing low mileage discount |
| Report, rule and log | What was reported, the approved design rule and the application log |
| 1. Reproduce | Sends a quote request with the vehicle, miles, start date and school employee box you choose |
| 2. Test a patch | Shows the original code beside a candidate patch and runs the unit tests on both |
| 3. Release | Releases the chosen patch if its tests pass, and writes a stand-up note |

## Why it is built this way

- **The expected test values are typed in by hand.** The code under test does not work them out, so a patch is not compared with its own output. A wrong typed value would still let wrong code pass.
- **Each fault comes with a tempting quick patch.** The leap day quick patch fixes the reported date and breaks three others. The payment and mileage quick patches leave failures behind. The two candidate patches are prepared in advance. You cannot write your own.
- **The server runs the tests again on release.** A patch with a failing test gets a refusal, whatever the page shows. The limit: the quote request takes its list of released patches from the browser and does not check it against a release.
- **The code on screen is cut from the file that is compiled.** `Rules.cs` is built into the program and also embedded in it as text. The page shows only the marked methods, not the whole file.

![The unit test table comparing production with a quick patch](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/educator-premium-defect-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[One web page] -->|list faults| A[ASP.NET Core API]
  P -->|quote request| A
  P -->|run tests, release| A
  A --> Q[Quote pricing]
  A --> T[Faults and unit checks]
  Q --> R[Rules: shipped, quick, design]
  T --> R
  A -->|code shown on page| R
```

## Stack

| Layer | Choice |
|---|---|
| Language | C# |
| Runtime and API | .NET 8, ASP.NET Core minimal API |
| Page | One HTML file with its script inline |
| Storage | No database. Released patches live in the open page |
| Tests | xUnit |

## Run it

You need the .NET 8 SDK.

```sh
git clone https://github.com/MarcBittner/ai-portfolio.git
cd ai-portfolio/projects/educator-premium-defect-desk
dotnet test tests/PremiumDesk.Tests
dotnet run --project src/PremiumDesk.Api
```

Then open http://localhost:5000.

## Technical details

**The quote.** A base premium by vehicle (sedan, SUV or truck) is multiplied by a mileage factor and, for school employees, by 0.92. The answer holds the annual premium, the mileage factor, 12 payments and their total, the renewal date and the log lines. A quote that is priced, or that fails while pricing, carries an `X-Correlation-Id` header that also appears in the log.

**Limits.** The quote service accepts miles from 0 to 100,000 and start years from 2000 to 2100. An unknown vehicle or a value outside those ranges gets HTTP 400. Releasing changes nothing on the server: it is remembered by your open page, so reload to start again.

**Privacy.** There is no sign-in. The service logs what you send in a quote request. Do not enter real details.

**Tests.** The xUnit tests cover the three rule sets, the design payment schedule for each cent amount from $300 to $2,000, and the API's success, refusal and failure answers.

**Not included.** Sign-in, a database, and a real pipeline that deploys a patch.
