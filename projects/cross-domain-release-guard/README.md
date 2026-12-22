# cross-domain-release-guard

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://cross-domain-release-guard-demo.tanglement.dev

![transfer queue with released and held files and an open support ticket](docs/screenshot.png)

An organisation lets files leave a restricted network only after they are checked. When a good file is wrongly held, someone in third-line support has to find out why and fix the rule without letting a bad file through. This guard shows what it released and held, traces each decision, and refuses a new rule that fails the acceptance tests. All files are invented.

## Try it

1. Press **Reset sample data**. One file reads **RELEASED** and three read **HELD**, each with its reason.
2. On the **fuel-state-77.json** row press **Trace**. The **Content** stage failed: the blocked term SOURCE matched inside the word "resources".
3. In **Blocked terms** delete `SOURCE, ` so that only `CODEWORD` is left, then press **Promote policy**. It is refused because 2 acceptance scenarios fail.
4. Put `SOURCE, CODEWORD` back, set **Match** to **Whole words only**, press **Run acceptance tests** (all 9 pass), then **Promote policy**.
5. Press **Replay** on the **fuel-state-77.json** row. It now reads **RELEASED**.

## Why it is built this way

- Checks run in a fixed order and stop at the first failure, so a file of the wrong type is never handed to a parser.
- The acceptance scenarios include files that must still be held. A fix that only silences the complaint cannot be promoted.
- Every step is written to an audit trail where each entry hashes the one before, so an edited or removed row shows up.
- The same file is released once. A second copy is marked **DUPLICATE**.

## Technical details

- Java 21, Spring Boot 3, Spring Data JPA on an in-memory H2 database, REST API, one static page.
- The checks are a plain class with no I/O: size, declared type against content, strict XML (no DOCTYPE) or JSON parsing, classification marking, blocked terms, long encoded blocks.
- Tests (JUnit 5): unit tests for the checks, the acceptance scenarios in given/then form, API tests for the support fix and replay, audit tampering, and a latency bound over 5,000 files.
- Data resets on restart and visitors share it.
- Not included: sign-in, a message queue, virus scanning, binary file formats, an external database. A real guard would also run as separate processes on each side.

```sh
docker build -t cross-domain-release-guard . && docker run -p 8080:8080 cross-domain-release-guard
```
