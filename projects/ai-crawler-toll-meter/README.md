# ai-crawler-toll-meter

**Live:** https://ai-crawler-toll-meter.demo.tanglement.ai

AI crawlers read publishers' pages and the publisher often gets nothing. A gate in front of the site can charge for each read, but the money is only as good as the count: a retried request must not be billed twice, and someone pretending to be a paying crawler must not get in or run up its bill.

This is that gate, written in Go. People read free. A known crawler is checked against its published addresses, priced by what it reads and what it uses it for, and written to a usage ledger exactly once. All crawlers, addresses and prices are invented.

![The first screen: a request sent to the edge and the usage ledger it feeds](docs/screenshot.png)

## Try it (about three minutes)

1. Press **Paid crawler reads a story**: HTTP 200, and one record appears in the ledger.
2. Press **Same request, retried**: served again, charged nothing.
3. Press **Impostor using its name**: HTTP 403, because the address is not one that crawler publishes.
4. Press **Shopping agent, no agreement**: HTTP 402 Payment Required.
5. In section 3, press **Classify it** for a bot nobody has seen, then **Approve and start billing** and send its request again.
6. Press **Run the storm**: 8,000 reads plus thousands of retries from 32 goroutines, and the ledger still holds exactly 8,000 records.
7. Press **Run the eval**.

The gate also answers real requests:

```bash
curl -i https://ai-crawler-toll-meter.demo.tanglement.ai/site/news/story                         # 402 with a price
curl -i -A ExampleTrainBot/1.0 https://ai-crawler-toll-meter.demo.tanglement.ai/site/news/story  # 403, wrong address
```

## Why it is built this way

- **Record first, then serve.** A paid page is served only once its usage record exists.
- **One record per request id.** A retry finds the record and adds nothing. The same id for a different page is refused, so a charge cannot be hidden behind another.
- **A name is not an identity.** Anyone can send any user agent, so a crawler also has to come from its own address range.
- **Money is integers.** Prices are in millionths of a dollar and totals match the price list exactly.
- **The model proposes, a person approves.** A language model reads an unknown bot's user agent and must quote the words that show what it is for. Code checks the quote is really there. Nothing is billed until someone approves.

## Run it

```bash
cd projects/ai-crawler-toll-meter
go run ./cmd/tollmeter          # http://127.0.0.1:8080
go test -race ./...
go run ./cmd/tollmeter eval
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway to have a model classify new bots. Without it, or when the model's quote does not check out, keyword rules answer and the page says so.

## Technical details

Go standard library only, one static binary, one page of plain JavaScript.

| Part | Where |
|---|---|
| Identify, price, idempotent ledger | `internal/toll/toll.go` |
| Concurrent retry storm | `internal/toll/burst.go` |
| Model classification and the checks on it | `internal/toll/classify.go` |
| Labelled request eval | `internal/toll/eval.go` |
| HTTP API and the live gate at `/site/` | `internal/server/server.go` |

- The ledger key is crawler plus request id. Lookup and insert happen under one lock, which a test hits with 200 concurrent copies of one request.
- The live gate trusts only the last `X-Forwarded-For` entry, the one the reverse proxy adds.
- An approved bot is registered for the single address it was seen on.
- The eval checks status and charge for each kind of request and reports each kind separately.
- The ledger is in memory and resets on restart. With more than one instance, the same rule would be a unique key in a shared database, with records streamed to billing from there.
