# Agent Test Blind Spots

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-test-blind-spots-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Java 21](https://img.shields.io/badge/Java-21-e76f00)](https://openjdk.org/projects/jdk/21/)
[![Spring Boot 3.3](https://img.shields.io/badge/Spring_Boot-3.3-6DB33F?logo=springboot&logoColor=white)](https://spring.io/projects/spring-boot)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-20232a?logo=react)](https://react.dev/)

For developers who merge Java written by a coding agent. Its tests are
green, but that says little when the same agent wrote the code. This app puts one small mistake at a time into the
changed lines and shows which mistakes the tests let through, with a real call as proof when it finds one.

**Live demo: [agent-test-blind-spots-demo.tanglement.dev](https://agent-test-blind-spots-demo.tanglement.dev)**

All samples are invented.

![A payment retry change with green tests and seven gaps](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-test-blind-spots/docs/screenshot.png)

## Try it

1. Open the page. **Payment retry** is checked at once. 8 green tests run every changed line, but 7 of 28 wrong versions pass too. The verdict: **Do not merge yet**.
2. Gap 1 is on line 13. With 4 calls made, the code allows a fifth. Press **What does the ticket say?** to see rule 1, at most 4 calls.
3. Press **The other version is right, add this test**. The new test goes red: the agent's code has a mistake its own tests hid.
4. Press **Use it on line** 13. All 9 tests are green and 6 gaps are left.
5. Open **Invoice VAT** to see tests that notice all 5 wrong versions, or **My own code** to paste a change of yours.

## What it does

| Part | What it does |
|---|---|
| Verdict | Merge or not yet, and why. One square per wrong version |
| New code | Marks changed lines and counts the gaps on each |
| Gap | The line now, the other version, a call that tells them apart, and both answers |
| Ticket | Points at the rule that may decide the gap |
| Tests | Each test on the new code and on the old code. Green on both proves little about the change |
| Edit code and tests | Takes your own code, tests, old code and ticket |

## How the AI is kept honest

- **The gaps do not come from a model.** The app compiles each wrong version and runs the JUnit tests on it. Then it looks for a call that tells them apart. The set of mistakes is fixed, so a clean result is not a proof.
- **A difference has to show twice.** The call runs again in two freshly loaded copies of the code, so leftovers from earlier calls do not count. Code that uses random numbers or the clock can still show a false gap.
- **The model only reads the ticket.** It must quote a ticket line. If the quote, or a number in its reason, was not in its input, the answer is dropped. Its choice can still be wrong.
- **It works without a model.** Shared words and numbers then point at a ticket line, which may be the wrong one, and no side is picked. The screen says which of the two you see.
- **A person decides.** A test is added when you say which answer is right. A wrong choice adds a wrong test.

![After the fix: nine green tests, six gaps left, and the list of what was changed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-test-blind-spots/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser, holds the code] -->|REST| S[Spring Boot server]
  S -->|one process per check| W[Java worker]
  W --> C[javac in memory] --> G[Allow list and step counter] --> J[JUnit runs]
  J -->|all green on a wrong version| I[Search for a call]
  S -->|ticket question| M[Model gateway, optional]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Java 21, Spring Boot 3.3 |
| Worker | javac Tree API, ASM, JUnit |
| Screen | TypeScript, React 18, Vite |
| Tests | JUnit, AssertJ, Vitest |

## Run it

Needs Docker:

```bash
docker build -t agent-test-blind-spots .
docker run --rm -m 256m -p 8080:8080 agent-test-blind-spots
# open http://localhost:8080
```

The tests need Java 21, Gradle 8 and Node 22:

```bash
gradle test
cd web && npm ci && npm test
```

## Technical details

- **Wrong versions:** limits one step off, dropped conditions, checks turned round, swapped operators, numbers one off, other rounding, calls left out. Only changed lines count.
- **Search:** starts from the calls the tests made and changes one or two arguments. If it finds no call, the app asks you to look.
- **Safety:** pasted code may only name classes on a list: no files, network, threads or reflection. The worker has a 64 MB heap, no environment variables and a 55 second limit. It guards a demo; it is not a hardened sandbox.
- **Privacy:** the server stores no visitor code. The browser tab keeps your draft until you close it. A connected model gets the ticket, the line and the call.
- **Limits:** one Java file and one test class of 20,000 characters each, no frameworks or mocks, at most 80 wrong versions. One check runs at a time and four can wait. It cannot find a rule that nobody wrote into the code.
- **Model:** set `LLM_GATEWAY_URL` to an OpenAI-compatible address. `LLM_MODEL`, `LLM_API_KEY` and `LLM_TIMEOUT` are optional.
- **Tests:** the sample gaps were worked out by hand; the checker has to find exactly those. Others cover refused code, endless loops, memory and crowds.
- **Not included:** sign-in, reading pull requests, projects with several files.
