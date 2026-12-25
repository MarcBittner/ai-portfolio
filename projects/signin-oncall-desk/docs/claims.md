# Claims

- "Lists four endpoints with their state and how fast each is failing" | world.go:44 | live page showed four rows
- "Offers five actions on a paged outage, each with a written note once pressed" | world.go:35 | live page showed five action buttons
- "A page needs a long and a short window over the limit." | slo.go:45 | live page: US /userinfo had a high 5 minute burn and no page
- "The desk decides who is paged from the state when the shift opens, so a spike that keeps growing later does not page." | shift.go:80 | read the code (firedAtOpen)
- "Resolve is checked against the error rate." | shift.go:85 | live page refused Resolve after Add more pods
- "It is refused until each rule that paged has its short window back under the limit." | shift.go:85 | live page: refused before rollback, accepted after
- "One rule table for the pager and the export." | slo.go:24 | read the code; go test ./...
- "The timeline is not typed by hand." | shift.go:240 | live page review and handoff listed the pressed actions
- "A shift may hold up to 200 steps, and one wait is at most 60 minutes." | shift.go:20 | read the code
- "FastBurn is 14.4 times over one hour and five minutes." | slo.go:25 | live page rule table
- "SlowBurn is 6 times over six hours and thirty minutes." | slo.go:26 | live page rule table

## Not run
- `git clone`: the commands after it were run from a sparse checkout.
- The Terraform text was not applied anywhere.

## Pictures
pending

## Unsure
none
