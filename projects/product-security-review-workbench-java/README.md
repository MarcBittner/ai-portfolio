# Product security gate

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Java 21](https://img.shields.io/badge/Java-21-ED8B00?logo=openjdk&logoColor=white)](https://openjdk.org/)
[![Spring Boot 3.3](https://img.shields.io/badge/Spring_Boot-3.3-6DB33F?logo=springboot&logoColor=white)](https://spring.io/projects/spring-boot)

Before a product ships, someone has to read what several security scanners said about it and
decide whether to stop the release. This app takes the three reports from one build, merges
repeats, ranks what is left and gives a verdict.

No public demo is running right now. The steps below work on a local copy.

The sample is an invented device firmware with invented scan results.

![The gate verdict and the ranked findings](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/product-security-review-workbench-java/docs/main.webp)

## Try it

Start the app first (see Run it), then open it in a browser.

1. Press **Load sample CI run**, then **Run gate**. The sample's 17 raw findings become 14.
2. The verdict is FAIL. Open **why this score** on a row to see how its score was built. The total stays between 0 and 10.
3. Under **Suppressed by VEX**, one zlib CVE is listed as not affected and is not scored. In the list, one waiver is active and one has expired.
4. Delete the text in **CycloneDX SBOM** and press **Run gate** again. The reasons now include a missing SBOM.
5. Press **Model summary**. Without a model set up, it says the written summary is the answer.

## What it does

| Part | What it shows |
|---|---|
| Load sample CI run | A static analysis report, a parts list, a secrets report and waivers, open to editing |
| Findings, highest risk first | One row per merged finding with score, tier, place, tools and mapped requirements |
| Suppressed by VEX | Vulnerabilities the parts list marks as not affecting the product |
| Cyber Resilience Act, Annex I coverage of this run | Which requirements the findings touch, and where this run has no evidence |
| Model summary | A short text from a language model, with its citations checked |

## How the AI is kept honest

- **The model changes no number and no verdict.** Merging, scoring, the gate and the requirement mapping are plain Java. The limit: the model's sentences can still be wrong about meaning.
- **The summary's citations are checked against the scored findings.** An unknown id written like F-99 or CVE-1999-0001 rejects the text. The limit: other spellings are not read, a longer id can slip through, and a suppressed CVE is rejected too.
- **The score is more than the tool's severity.** Known exploitation, a verified secret, repeat reports and exposed paths raise the score, up to 10, and test paths lower it. The limit: exposure is judged by folder names alone.
- **An expired waiver no longer unblocks a finding.** A waiver has a date and counts through that date. The limit: the sample is judged as of a fixed date, and waivers are not stored.

![The requirement coverage table](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/product-security-review-workbench-java/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  S[SARIF] --> I[Ingest]
  B[CycloneDX SBOM] --> I
  K[Secrets report] --> I
  I --> T[Merge, score, gate] --> C[CRA mapping] --> R[Report]
  W[Waivers] --> T
  R --> M[Model summary, if set] --> V[Id check]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Java 21 |
| Server | Spring Boot 3.3 |
| Parsing | Jackson |
| Page | One HTML file with an inline script |
| Tests | JUnit and MockMvc |

## Run it

You need JDK 21 and Gradle 8.10. From this folder:

```sh
gradle test
gradle bootRun
```

Then open http://localhost:8080. Set LLM_GATEWAY_URL to use a model.

## Technical details

- **Merging.** Parts findings merge by component and CVE. Code and secret findings merge by file and weakness class when within two lines of the first one. Findings with no class count as one class.
- **Gate.** A finding blocks when it scores 9 or more, is known to be exploited or is a verified secret, unless waived. A missing parts list also fails the gate.
- **Endpoints.** `GET /api/sample`, `POST /api/run`, `POST /api/summary` and `GET /health`.
- **Model.** An answer from the gateway's offline tier is not used.
- **Not included.** Running scanners, fetching results from a build system, or judging reachability beyond path rules. The requirement mapping is engineering guidance, not legal advice.
