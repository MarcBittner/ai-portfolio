# Claims

- "The first row is two 8-GPU instances from Brackenfield at $38.24 per hour." | internal/exchange/offers.go:105 | browser walk on a local run: pressed Cheapest that fits, row 1 was off_09 x2 at $38.24
- "The timeline shows a 503 error, a fallback to a cheaper spot offer, then a running job." | internal/exchange/launch.go:119 | browser walk: fell back to off_42 ($1.89 spot) and ran
- "Two providers quote and three decline, each with a reason." | internal/exchange/quotes.go:139 | browser walk, scenario 1: 2 quoted, 3 declined
- "A failed provider is a normal case." | internal/exchange/launch.go:119 | browser walk with Brackenfield down, and a second Tessarae launch giving 429 then fallback
- "One job, two schedulers." | internal/exchange/adapters.go:13 | browser walk: both job texts shown after one launch
- "Quote replies are comparable." | internal/exchange/quotes.go:120 | browser walk: three scenarios, each provider quoted or declined with a reason
- "Terms under 12 months or over 60 months are refused." | internal/exchange/quotes.go:80 | term 6 in the page was refused; go test ./...
- "Restricted clusters stay on site." | internal/exchange/offers.go:240 | pressed Sell idle GPUs on denver-onsite: refused
- "The server holds 300 sessions and drops the least recently used one to make room." | internal/server/server.go:18 | read the code; not loaded with 300 sessions

- "Each visitor gets a private copy, tracked by a cookie that expires after 6 hours." | internal/server/server.go:59 | curl on a local run showed Max-Age=21600

## Not run
- `git clone`: the commands after it were run from a sparse checkout. There is no live address.

## Pictures
pending

## Unsure
none
