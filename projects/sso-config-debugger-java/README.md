# Single sign-on setup debugger

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://sso-config-debugger-java.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Java](https://img.shields.io/badge/Java-21-ED8B00?logo=openjdk&logoColor=white)](https://openjdk.org/)
[![Spring Boot 3.3](https://img.shields.io/badge/Spring_Boot-3.3-6DB33F?logo=springboot&logoColor=white)](https://spring.io/projects/spring-boot)
[![Gradle](https://img.shields.io/badge/Gradle-02303A?logo=gradle&logoColor=white)](https://gradle.org/)

When staff at a customer company cannot sign in to your product, the cause is often one wrong
value in their sign-in setup. This app reads the settings, names what is wrong and says how to
fix it.

**Live demo: [sso-config-debugger-java.demo.tanglement.ai](https://sso-config-debugger-java.demo.tanglement.ai)**

The three customers and their settings are invented.

![A broken sign-in setup with each failed check and its fix](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/sso-config-debugger-java/docs/main.webp)

## Try it

1. Press **Customer 1**, then **Diagnose**. The verdict reads BROKEN, with 4 failing checks and 2 warnings. One cause is a trailing slash on the issuer address.
2. Press **Customer 2**, then **Diagnose**. You see an expired login message, a wrong web address and a yes/no value sent as text.
3. Press **Customer 3**, then **Diagnose**. This setup reads HEALTHY.
4. In the box, change the value after "aud" to another word and press **Diagnose** again. The audience check now fails.
5. Delete the last brace and press **Diagnose**. The page says the text is not valid JSON.

## What it does

| Part | What it does |
|---|---|
| Customer buttons | Load one of three prepared setups into the box |
| Settings box | Holds the setup as JSON text that you can edit or replace |
| Verdict | Reads BROKEN, WORKS, RISKY or HEALTHY, with counts |
| Findings table | One row for each check: area, result, what is wrong and the fix |

The checks cover three areas. OIDC and SAML are two common ways to sign in. SCIM is a standard way to create and update user accounts.

## Why it is built this way

- **Rules are plain code, so the same settings give the same report.** No model is called and no identity provider is contacted. The limit: it judges the values you paste and cannot test a real login.
- **Sign-in addresses are compared character for character.** The issuer, the redirect address and the SAML return address are matched as text, so a trailing slash or http for https fails. The limit: an issuer or SAML return address left out on both sides counts as matching.
- **Problems that block sign-in or weaken it are ranked apart.** A failed check gives BROKEN; a warning alone gives WORKS, RISKY. The limit: the split is this demo's own judgement, and HEALTHY means only that these checks passed.
- **A signature or certificate is read from the fields, not verified.** The SAML checks read yes/no flags, an algorithm name and dates from the settings. The limit: a setup that claims to be signed is taken at its word.
- **Only the sections you send are checked.** A setup can hold OIDC, SAML, SCIM or a mix, and one with none of them is turned down. The limit: a section of the wrong shape can produce a server error instead of a clear message.

![The SAML and account sync findings for the second customer](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/sso-config-debugger-java/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Web page] -->|GET /api/sample| A[Spring controller]
  P -->|POST /api/diagnose| A
  A --> C[Check.java]
  C --> O[OIDC rules]
  C --> S[SAML rules]
  C --> M[SCIM rules]
  C -->|verdict and findings| P
```

## Stack

| Layer | Choice |
|---|---|
| Language | Java 21 |
| Web | Spring Boot 3.3 |
| Page | One static HTML file with its own script |
| Build | Gradle |
| Tests | JUnit through Spring Boot's test starter |
| Packaging | Dockerfile |

## Run it

You need a Java 21 JDK and Gradle 8.10. From this folder:

```sh
gradle test
gradle bootRun
```

Then open http://localhost:8080.

## Technical details

- **Checks.** Among them: exact redirect address, S256 PKCE for public clients, no implicit flow, audience, signing algorithm, nonce, token lifetime, clock difference, SAML expiry and certificate date, and whether the SCIM active field is true or false rather than text.
- **Warnings.** A certificate near its end and a count of primary emails other than one raise warnings. Values such as "public" must be typed in lowercase.
- **Endpoints.** `GET /health`, `GET /api/sample` and `POST /api/diagnose`.
- **Privacy.** The app has no database and no sign-in.
- **Tests.** Four tests cover the three prepared customers, the endpoint and an empty request.
- **Not included.** Reading provider metadata, checking real tokens or XML, and calling a SCIM server.
