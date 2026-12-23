# dataverse-release-gate

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://dataverse-release-gate-demo.tanglement.dev

![release review screen](docs/screenshot.png)

A manufacturer is about to move a new Dynamics 365 CE and Power Platform solution into production. One typed-in development address, one missing column or one slow plug-in can fail the import or stop technicians saving work orders. This demo reviews the release before it moves, says what blocks it and why, and shows which users can reach which records. All data is invented.

## Try it

1. The page opens on **Release** *Field Service work orders 2.4* with **Target environment** *Prod*. It reads **Blocked for Prod: 7 blockers, 1 warning, 10 checks**.
2. Press **Apply fix** on the *ReserveParts* row. The blocker count drops to 6.
3. Under **Who can reach which records**, keep **User** *Field technician* and **Table** *workorder*, and set **Action** to *Write*. Only the technician's own record is *Allowed*, with the reason next to each row.
4. Press **Write design record** for a review note listing the decision and every open item.
5. Choose **Release** *Customer Service cases 3.0*. The Copilot agent is blocked because it can quote a credit limit to anyone who asks.

## Why it is built this way

- The checks are code, not a language model. A release gate has to give the same answer every time and name the rule it applied.
- The review runs on a plain solution manifest that you can edit at the bottom of the page, so you can break a release yourself and see what is caught.
- Nothing is stored. The browser holds the release and the server only judges it, so visitors cannot disturb each other.
- Record access follows Dataverse privilege depth (user, business unit, parent and child, organization), because "has the role" does not say which records a person reaches.

## Technical details

- C# on .NET 8 (ASP.NET Core minimal API) with a plain HTML and JavaScript page. One Docker image.
- The manifest is a simplified model made for this demo. It is not the Dataverse solution file format, and the app does not connect to a Dataverse environment.
- **Apply fix** changes the manifest to the corrected state. The value it fills in for a missing environment variable is a placeholder.
- Tests: xUnit for each sample's findings, that applying every fix clears a release, privilege depth, and the API's handling of bad input.
- Not included: sign-in, record sharing and teams in the access check, solution layering analysis.

```sh
docker build -t dataverse-release-gate . && docker run -p 8080:8080 dataverse-release-gate
```
