# Product security gate (Java 21, Spring Boot)

Takes the three security reports one CI run produces for a product, SAST in SARIF, SCA as a CycloneDX SBOM and a secrets-scan report, and turns them into one deduplicated, risk-ranked list, a pipeline verdict, and a map to the EU Cyber Resilience Act (Annex I).

Live demo: https://product-security-review-workbench-java.demo.tanglement.ai

The sample is a fictional C++ edge-gateway firmware with a Java management service, scanned by two analyzers, an SBOM generator and a secrets scanner. All data is synthetic.

## Try it (about 2 minutes)

1. Press **Load sample CI run**, then **Run gate**.
2. 17 raw findings become 14: the same out-of-bounds write reported by two analyzers on adjacent lines is one finding, and a hard-coded password seen by a SAST rule and the secrets scanner is one finding.
3. The gate is FAIL. Blockers are a known-exploited library (Log4Shell, Spring4Shell), a live AWS key, an overflow on the network path and an unsigned firmware update. Open **why this score** on any row to see each point added or removed.
4. A VEX statement in the SBOM marks one critical zlib CVE as not affected; it is listed as suppressed, not scored. One waiver is active (the curl finding stops blocking) and one expired on 2026-11-30 (that finding is back on the list, flagged).
5. The CRA table shows which Annex I requirement each finding touches and which requirements this run cannot evidence at all.
6. Edit any of the JSON, delete the SBOM and run again: the gate fails because CRA Annex I Part II(1) expects one.
7. Press **Model summary**. A language model writes two sentences; code rejects the text if it cites a finding id or CVE that is not in the report.

## Why it is built this way

- Code decides, the model narrates. Normalisation, dedupe, score, tier, verdict and CRA mapping are plain Java with unit tests. The model never changes a number.
- Risk-based triage, not severity sorting. Base score from the tool, plus known-exploited (+2), live secret (+1.5), corroboration by a second tool (+0.5), externally reachable path (+1), minus test and fixture paths (-3). Every row shows its arithmetic.
- Exception handling is first-class: a waiver names an owner, a reason and an expiry, and an expired waiver stops counting on the day it expires.
- The CRA mapping is by CWE and finding source (for example CWE-494 maps to Annex I Part I 2(f) and Part II(7); a secret maps to 2(b) and 2(d)). It is engineering guidance, not legal advice, and a requirement with no findings is reported as "no findings", never as met.

What it does not do: run scanners, fetch results from a CI provider, or judge reachability beyond path rules. Waivers live in the request, not a database.

## Technical details

- Java 21, Spring Boot 3.3, Gradle. Jackson parses SARIF 2.1, CycloneDX 1.5 (components, vulnerabilities, VEX analysis state, CISA KEV property) and gitleaks-style JSON.
- Dedupe key: SCA by component and CVE; SAST and secrets by file and CWE with a two-line window.
- `GET /api/sample`, `POST /api/run`, `POST /api/summary`, `GET /health`. Without `LLM_GATEWAY_URL` the model step is skipped and says so; an offline-tier answer is labelled and not used.
- Tests: `gradle test` (JUnit 5, MockMvc). Container: `Dockerfile`, port from `$PORT`.
