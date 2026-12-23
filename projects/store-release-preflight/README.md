# store-release-preflight

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://store-release-preflight-demo.tanglement.dev

![preflight screen showing 12 of 17 devices that would fail](docs/screenshot.png)

A restaurant software team is about to send a new client version to the registers, kiosks and kitchen screens in its stores. This page says which devices would fail and why, before anything ships. It also helps with the support tickets that follow a bad release. The stores, devices, logs and tickets are invented.

## Try it

1. Press **Reset sample data**. The top line says 12 of 17 devices would fail.
2. Press **Diagnose T-311**. You see the likely cause, the log lines behind it, the next steps and a reply for the support team.
3. Press **Deploy kitchen-router 3.2 (now 3.1)**. The count drops to 5, and the T-311 diagnosis changes to match.
4. Press **Add missing setting to store 104**, then **Add missing setting to store 106**. The count drops to 3.
5. Press **Build rollout plan**. You get a runbook: a pilot store, then the rest, and the three devices held back with the reason for each.

## Why it is built this way

- Verdicts are calculated from each device and from the service versions that are running. Nobody types a status, so a fix shows up at once.
- Cloud services go before clients in every plan, because a new client that meets an old service fails in front of a guest.
- Diagnosis uses fixed rules over logs and device facts, not a language model. The same ticket always gives the same answer, and each answer shows its evidence.
- A device on an unsupported Windows version is marked at risk, not blocked: the update would install, and the decision belongs to a person.

## Technical details

- C# on .NET 8, ASP.NET Core minimal API, SQLite through parameterised SQL, plain HTML and JavaScript.
- One Docker image. The database is rebuilt on every start, and visitors share it.
- Tests (xUnit): version comparison, each blocker, the fixes and reset, the rollout plan, and the diagnoses.
- The deploy buttons change the sample data only. Nothing real is deployed.
- Windows end of servicing dates are typed in from the vendor's lifecycle pages and do not include paid extended updates.
- Not included: sign-in, a device agent, live monitoring feeds.

```sh
docker build -t store-release-preflight . && docker run -p 8080:8080 store-release-preflight
```
