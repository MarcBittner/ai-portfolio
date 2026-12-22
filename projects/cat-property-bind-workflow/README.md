# cat-property-bind-workflow

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://cat-property-bind-workflow-demo.tanglement.dev

![a homeowners policy bound after a payment timeout, with each step listed](docs/screenshot.png)

Selling home insurance where storms hit means taking a payment, holding some of the county's storm capacity and issuing a policy. It has to happen exactly once or not at all, even when a partner sends the request twice, a system is down, or a storm is named halfway through. This demo does that and lets you break it on purpose. All data and rates are invented.

## Try it
1. Under **Quote**, keep **County** on **Charleston** and press **Get quote**. You see each factor behind the price.
2. Under **Bind, and break it**, keep **Payment times out after the money is taken** and press **Bind**. The payment step is tried twice, and the home is charged once.
3. Press **Partner retries the same request**. The first result comes back and no second policy is issued.
4. Choose **A storm is named while payment is in flight**, press **Get quote**, then **Bind**. The money is refunded and the capacity released. Press **Reset**.
5. Choose **Galveston**, press **Get quote**, choose **Nothing** as what goes wrong, and press **Bind** five times. The fifth is declined for capacity before any money moves.

## Why it is built this way
- One workflow owns the whole bind, so "where is this request" has one answer.
- Each step that changes something records how to undo it first, so a later failure leaves nothing behind.
- The storm check runs again just before the policy is issued, because a storm can be named after the first check.
- The request's own key names the workflow and is passed to payment and policy calls, so a repeat cannot charge twice.

## Technical details
- Java 21, Spring Boot 3.3, Temporal Java SDK 1.27, one static page.
- `POST /api/quotes`, `POST /api/binds` (header `Idempotency-Key`), `GET /api/exposure`, `POST /api/moratorium/{county}?on=true`, `GET /health`.
- The live page uses the Temporal SDK's in-memory server, so history is lost on restart. `TEMPORAL_ADDRESS=host:7233` selects a real server.
- Tests (`gradle test`) cover the retried payment, the repeated request, the storm mid-bind, a policy rejection and the capacity limit.
- Not included: a real payment processor, policy system or database (all are in-memory stand-ins), and sign-in.

```sh
docker build -t cat-bind . && docker run -p 8080:8080 cat-bind
```
