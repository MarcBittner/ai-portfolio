# Old bill, new bill: did the AI rewrite change it?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://rewrite-same-bill-check.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Java 21](https://img.shields.io/badge/Java-21-007396?logo=openjdk&logoColor=white)](https://openjdk.org/)
[![Spring Boot](https://img.shields.io/badge/Spring_Boot-6DB33F?logo=springboot&logoColor=white)](https://spring.io/projects/spring-boot)
![Claude, recorded answers](https://img.shields.io/badge/Claude-recorded_answers-D97757)

A team lets an AI tool rewrite an old billing program. Before it goes live, someone has to know that
every customer still gets the same bill. This app runs the old code and the new code on the same
500 past orders, compares each bill to the cent, and shows the lines behind any difference.

**Live demo: [rewrite-same-bill-check.demo.tanglement.ai](https://rewrite-same-bill-check.demo.tanglement.ai)**

The orders, prices, tax rates and rules are made up.

![Bills that differ, with the two lines of code behind them](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/rewrite-same-bill-check/docs/screenshot.png)

## Try it

1. Press **Run all 500 orders**. It reads "All 500 of 500 bills are the same to the cent."
2. Tick **Add one more rule to the old program: $2.00 off for every 24 items in an order** and press **Run all 500 again**. Now 202 bills differ and 298 match. Two lines of code appear, old beside new.
3. Choose **Second try, after the AI saw 20 wrong bills** and press **Run all 500 again**. All 500 match.
4. Under **Change one order**, keep order 1 and set **Items** to 23, then 24. At 24 both programs give a discount of 48.41, which includes the extra 2.00.

**Show me how it works, in 4 steps** walks the same path. **Start over** brings back the first visit.

## What it does

| Part | What it does |
|---|---|
| Old program | `InvoiceManagerBean`, a Java class in the style of 2005 |
| Replacements | Two Spring services written by a Claude model |
| Run | Counts the bills that match and lists those that differ |
| Two lines | Shows the discount line of the old class and of the chosen replacement |
| Change one order | Picks price, items and state from fixed lists and shows both bills |

## Who runs it this way

Comparing old and new code on the same input is an established method.
[Diffy](https://github.com/opendiffy/diffy) sends each request to the old and the new service and
compares the responses. It was [built at Twitter](https://github.com/twitter-archive/diffy).
[Scientist](https://github.com/github/scientist) runs both paths inside one program and keeps
returning the old result. This demo does the comparison on stored orders.

## How the AI is kept honest

- **The answers are saved as they came.** A test checks that each Java file equals the recorded answer, and the page links to the prompts.
- **The first try matched, and the page says so.** It kept the old floating-point arithmetic, so it differs on none of the 500 orders.
- **The missed rule was hidden on purpose.** The model got the old class with the marked rule cut out. A test checks that nothing else was removed.
- **The second try never saw the rule.** It got 20 differing bills and worked it out. With the rule switched off, it now differs, and the page shows that too.
- **Code does the comparing.** `Comparison` checks five amounts per bill. No model is called while the app runs.

A match on 500 orders is not proof for every possible order.

![One changed order, old bill beside new bill](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/rewrite-same-bill-check/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser, one HTML page] --> A[Api, Spring Boot]
  O[SampleOrders, 500 from a fixed seed] --> A
  A --> C[Comparison]
  C --> L[LegacyBilling and InvoiceManagerBean]
  C --> R[FirstTry or SecondTry InvoiceService]
  A --> S[CauseLines, read from the sources in the jar]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Java 21, Spring Boot 3.5 |
| Page | Plain HTML and JavaScript |
| Data | In memory, no database |
| AI | Claude, recorded while building |
| Tests | JUnit 5 and MockMvc |
| Image | A `jlink` Java runtime on Alpine |

## Run it

Needs JDK 21 and Gradle 8. Then open `http://localhost:8080`.

```bash
gradle test bootJar
java -Xmx160m -jar build/libs/app.jar
```

## Technical details

- **Privacy:** no sign-in, no cookies, nothing typed, nothing stored. Each answer is worked out from the request alone.
- **Limits:** only offered values are accepted; others get a 422 or 400 answer.
- **Data:** 500 orders of one product each, made from a fixed seed.
- **Tests:** the counts, the cut prompt, the unchanged answers, every order the lists can make, and the refusals.
- **Assumptions:** the old program's bills are the correct ones, including how it rounds.
- **Left out:** a code editor, running visitor code, speed figures and a live model. None is needed to answer the question.
- **Main choice:** run both programs and compare. The option not taken was asking a model to review the rewrite.
- **At ten times the size:** run orders in batches, store results and page the table.
- **Legal duties:** none arise here, as there is no personal data. Real past orders would need masking first.
