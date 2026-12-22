package main

import (
	"math"
	"sort"
	"strings"
	"unicode"
)

type Doc struct {
	ID    string `json:"id"`
	Title string `json:"title"`
	Text  string `json:"text"`
}

var runbooks = []Doc{
	{"RB-01", "Stuck pending transaction", "A transaction stays pending when its gas price is below what the network currently asks. Compare the transaction gas price with the live gas price. Tell the user to speed up or cancel by sending a replacement with the same nonce and a higher fee. Support never signs or broadcasts for the user."},
	{"RB-02", "Failed swap", "A swap that reverts still spends gas. The usual causes are slippage set too low or a token with a transfer fee. Read the receipt status. Explain that the tokens never left the wallet, only the network fee was spent, and fees are not refundable."},
	{"RB-03", "Funds sent on the wrong network", "If an address is the same on both networks, the user controls the funds there and only needs to add that network or token to the wallet. Confirm the chain where the transfer was included before answering. Never promise recovery from a custodial exchange deposit address."},
	{"RB-04", "Unlimited token approval or drainer", "An unlimited allowance to a flagged spender lets it move the token at any time. Screen the spender address. If it is flagged, escalate to the security team immediately, tell the user to revoke the approval and move remaining assets to a new wallet."},
	{"RB-05", "Recovery phrase or private key", "Nobody at support ever needs a recovery phrase or private key. If a user shares one, treat the wallet as compromised, do not repeat it, and escalate to security. Replies must never ask for it."},
	{"RB-06", "Fee reimbursement request", "Network fees go to validators and cannot be returned by the wallet. Goodwill credit above 25 USD needs approval from an operations lead. Record the reason."},
}

func tokens(s string) []string {
	return strings.FieldsFunc(strings.ToLower(s), func(r rune) bool { return !unicode.IsLetter(r) && !unicode.IsDigit(r) })
}

var stopwords = map[string]bool{"the": true, "and": true, "was": true, "but": true, "still": true, "not": true, "that": true, "this": true, "where": true, "are": true, "own": true, "has": true, "been": true, "all": true, "show": true, "says": true}

type Hit struct {
	Doc
	Score  float64 `json:"score"`
	Tokens int     `json:"tokens"`
	InUse  bool    `json:"in_context"`
}

// BM25 with k1=1.2, b=0.75, then packed into the context budget in score order.
func retrieve(query string, budget int) []Hit {
	df := map[string]int{}
	docs := make([][]string, len(runbooks))
	total := 0
	for i, d := range runbooks {
		docs[i] = tokens(d.Title + " " + d.Title + " " + d.Text)
		total += len(docs[i])
		seen := map[string]bool{}
		for _, t := range docs[i] {
			if !seen[t] {
				df[t]++
				seen[t] = true
			}
		}
	}
	avg, n := float64(total)/float64(len(docs)), float64(len(docs))
	q := map[string]bool{}
	for _, t := range tokens(query) {
		if len(t) > 2 && !stopwords[t] {
			q[t] = true
		}
	}
	var hits []Hit
	for i, d := range runbooks {
		tf := map[string]float64{}
		for _, t := range docs[i] {
			tf[t]++
		}
		score := 0.0
		for t := range q {
			if f := tf[t]; f > 0 {
				idf := math.Log(1 + (n-float64(df[t])+0.5)/(float64(df[t])+0.5))
				score += idf * f * 2.2 / (f + 1.2*(0.25+0.75*float64(len(docs[i]))/avg))
			}
		}
		if score > 0 {
			hits = append(hits, Hit{Doc: d, Score: math.Round(score*100) / 100, Tokens: len(tokens(d.Text))})
		}
	}
	sort.SliceStable(hits, func(a, b int) bool { return hits[a].Score > hits[b].Score })
	used := 0
	for i := range hits {
		if used+hits[i].Tokens <= budget {
			used += hits[i].Tokens
			hits[i].InUse = true
		}
	}
	if len(hits) > 4 {
		hits = hits[:4]
	}
	return hits
}
