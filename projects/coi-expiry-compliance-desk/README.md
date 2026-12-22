# coi-expiry-compliance-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://coi-expiry-compliance-desk-demo.tanglement.dev

![vendors with expired insurance and the reasons for one of them](docs/screenshot.png)

Before a contractor works on site, someone has to know that its certificate of insurance is current and large enough. This desk checks every vendor against each customer's requirements and gives a plain reason for every flag. All customers, vendors and certificates are invented.

## Try it
1. On **Compliance desk**, press the **expired** button next to the vendor count. The list shows only expired vendors.
2. Press **Open** on the first row. Each required coverage is listed with the sentence behind its status.
3. Press **Request GL renewal** (or the coverage shown). A line confirms the request was recorded; nothing is sent.
4. Press **Performance**, then **Run the benchmark**. The same query runs three ways, with time, query count and documents scanned for each.
5. Press **Tests**, then **Run the test suite**. The tests run on the server and print their results.

## Why it is built this way
- **The newest certificate for each coverage decides,** and expired outranks under limit, which outranks expiring, so one vendor gets one clear answer.
- **Lookups are batched or indexed,** because asking once per vendor scans the whole collection every time. The benchmark shows the difference.
- **A query counts as evidence only if it is the real one,** so the page measures on the server when you press the button rather than showing stored figures.

## Technical details
- TypeScript on Node 22, a GraphQL API (`POST /graphql`, page size capped at 50), React 18 bundled with esbuild.
- Collections are queried with MongoDB's query and aggregation language through `mingo`, in process. There is no MongoDB server, so timings say nothing about one.
- Data is generated from a fixed seed relative to today's date.
- Tests cover the rules, the three loading strategies (same answers, exact query counts), the aggregation pipeline and the HTTP API. The image build runs them.
- Not included: sign-in, file upload or reading of real certificates, sending of messages, a database that keeps data.

```sh
docker build -t coi-expiry-compliance-desk . && docker run -p 8080:8080 coi-expiry-compliance-desk
```
