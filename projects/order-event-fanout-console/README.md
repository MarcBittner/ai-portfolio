# order-event-fanout-console

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://order-event-fanout-console-demo.tanglement.dev

![order console with one order stuck in a dead-letter queue](docs/screenshot.png)

A shop places an order, and three services react to it: fulfillment, search and email. When one of them fails, someone has to find out where the order stopped, why, and whether it is safe to run it again. This console shows that for each order and answers the question in plain words, with sources. All orders are invented, and the AWS services are simulated.

## Try it

1. Press **Reset sample data**. In the table, click **ORD-1004**. Its **fulfillment queue** reads **dead-letter** and **ValidateOrder** reads **failed**, while search and email went through.
2. Press **Ask**, with the question **Why did this order stop?** already filled in. You get an answer with numbered sources you can open.
3. Press **Fix the address and redrive**. The order reads **Fulfilled** and every state up to it reads **succeeded**.
4. Set **Test order** to **Payment gateway times out twice** and press **Publish order**. **ChargePayment** reads **succeeded, 2 retries**, and the **Event log** shows the waits of 2 and 4 seconds.
5. Set **Test order** to **Carrier rejects the shipment** and press **Publish order**. **RefundPayment** and **ReleaseStock** run and the order reads **Cancelled**.

## Why it is built this way

- Each subscriber has its own queue, retry limit and dead-letter queue, so a search outage cannot hold up payment or shipping.
- Each consumer records what it has finished. The queue can deliver a message twice, and a second charge would be a real loss.
- The workflow is an Amazon States Language file with Retry and Catch rules, so the flow is reviewed as data.
- A language model words the answer and code checks it: every citation must exist, and it may not report a cancellation, refund or failure the records do not show. Otherwise the answer is built from the records, and the screen says so.

## Technical details

- Java 21, Spring Boot 3.3 REST API. Angular 20 web app in `web/`.
- SNS, SQS, Lambda and Step Functions are modelled in process. `StateMachine` runs the Task and Succeed subset of Amazon States Language on a simulated clock. Nothing calls AWS.
- Search over the runbooks is BM25 in memory, standing where OpenSearch would be. `LLM_GATEWAY_URL` names an OpenAI-compatible endpoint; without it answers come from the records.
- The rules were written first in `docs/SPEC.md`, each naming its test. `AGENTS.md` tells a coding agent how to change the project.
- Tests: JUnit for the queues, the workflow, the answer checks and the spec. CI runs them and builds the web app.
- Not included: Bedrock, DynamoDB, a real database, sign-in, infrastructure templates. State is in memory, resets on restart and is shared by all visitors.

```sh
docker build -t order-event-fanout-console . && docker run -p 8080:8080 order-event-fanout-console
```
