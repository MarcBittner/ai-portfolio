# Stream Fallback Desk

A streaming model gateway in Go: what the caller gets when a provider fails before, or in the middle of, an answer.

- Three made-up providers stream in OpenAI, Anthropic and Google formats over real HTTP on loopback; the gateway normalizes them into one event stream.
- Faults: 429, 503, dropped connection, error event after a 200, silent stall.
- Choices: fail, restart on the next provider, or keep the text and ask the next provider to continue (repeated words are cut).
- Per attempt: status, time to first token, tokens, cost, and cost paid for nothing. Missing usage is estimated and labelled.
- A 40-request burst with and without a circuit breaker.
- Paste a raw stream to check whether it really finished.

Providers, prices and text are invented. No model is called and nothing is stored. The continuing provider is simulated: a real model would not resume word for word, so a production gateway needs to judge the seam.

```
go test -race ./...
go run ./cmd/desk   # http://localhost:8080
```
