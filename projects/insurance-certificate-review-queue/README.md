# insurance-certificate-review-queue

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://insurance-certificate-review-queue-demo.tanglement.dev

![one certificate compared line by line with the customer's requirements](docs/screenshot.png)

Before a contractor starts work, someone has to read the insurance certificate their broker sends and decide whether it is good enough. This queue checks each certificate against the customer's requirements, puts the soonest job first and writes the list of corrections to send back. All customers, vendors, brokers and certificates are invented.

## Try it

1. Press **With problems**. Only certificates that fail at least one check are listed, soonest start date first.
2. Press **Review** on the first row. Each requirement is shown beside what the certificate says, marked **Pass** or **Fail**.
3. Press **Approve** with the box empty. It is refused: a failed check needs a written reason.
4. Press **Return to broker**. A numbered correction request appears, one line for each thing to fix. Nothing is sent.
5. Under **How fast the queue loads**, press **Measure**. The table shows how many documents the database reads with and without its index.

## Why it is built this way

- **The checks are plain functions, not judgement calls.** A reviewer can see why a line failed, and the same function writes the correction request.
- **An exception is allowed but never silent.** The server refuses to approve a failing certificate without a reason, and keeps the reason in the history.
- **Each decision states which version the reviewer saw.** If two people decide at once, one is recorded and the other is told.
- **The queue has its own index and vendor lookups are batched,** so load time follows the number waiting, not the number ever received.

## Technical details

- TypeScript on Node 22, a GraphQL API (`graphql`, `dataloader`), React 18 bundled with esbuild, MongoDB 7 through the official driver.
- One container runs MongoDB (listening only inside it) and the API. The sample data, about 6,000 past certificates and 48 waiting, is loaded again at each start. Visitors share it.
- Tests use Node's test runner: the rules and their boundaries, then the GraphQL API over HTTP against a real MongoDB (tenant separation, exception reasons, two reviewers at once, index and batching counts).
- Not included: sign-in, reading uploaded certificate files, sending email.

```sh
docker build -t certificate-queue . && docker run -p 8080:8080 certificate-queue
```
