# Claims

- "The first click raises Sunfold's spent amount by $1.06." | ads/ads.go:176 | live demo: billed $1.06
- "Shows up to two sponsored products in the chosen category, and why others were left out" | web/sdk.js:10 | live demo menu
- "The price comes from the next offer down." | ads/ads.go:173 | live cards showed price under bid
- "With no next offer it pays a floor of 25 cents." | ads/ads.go:171 | live Drinks and Vapes cards showed $0.25
- "Clicks on ads already shown are still billed past that share, up to the daily budget." | ads/ads.go:232 | read the code; go test ./...
- "Each ad shown gets a token." | ads/ads.go:183 | live demo: second click was a duplicate
- "A click beats a view." | ads/ads.go:262 | live order credited to last click; go test ./...
- "The server also starts over after 20,000 writes." | main.go:19 | read the code
- "A decision asks for one to four slots." | main.go:58 | read the code

- "The order is credited to that ad, and Sunfold shows one order and $18.00 in sales." | ads/ads.go:262 | live demo: Sales $18.00
- "With pacing it is last shown at 23:00, for the same spend." | ads/sim.go:35 | live demo: Run a full day showed $59.17 both ways, 14:00 and 23:00

## Not run
- `git clone`: the commands after it were run from a sparse checkout.

## Pictures
pending

## Unsure
none
