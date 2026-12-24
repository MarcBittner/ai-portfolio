package main

import (
	"errors"
	"fmt"
	"math"
	"regexp"
	"strconv"
	"strings"
)

const (
	netEthereum = "Ethereum"
	netBNB      = "BNB Smart Chain"
	netTron     = "Tron"
	netCosmos   = "Cosmos Hub"

	stPending   = "pending"
	stConfirmed = "confirmed"
	stFailed    = "failed"
	stNotFound  = "not found"
	stUnknown   = "no answer"
	stNoHash    = "no hash given"

	actWait    = "wait"
	actDone    = "arrived"
	actFailed  = "failed"
	actResend  = "send_again"
	actRevoke  = "revoke"
	actNothing = "nothing_to_do"
	actCredit  = "credit"
	actAskHash = "ask_hash"
	actHandOff = "hand_off"

	topicTransfer  = "transfer-status"
	topicApproval  = "token-approval"
	topicOldApprov = "token-approval-2023"
	topicCredit    = "fee-credit"
	topicUnstaking = "unstaking-wait"

	dailyLimitUSD = 50
)

// Settings is everything a release can change in the agent.
type Settings struct {
	Network   string // token_first | usdt_is_bnb | named_first
	Search    string // all | newest | skip_retired
	MatchBar  float64
	Unstaking bool
	Timeout   string // not_found | pending | retry
	Finality  string // any | twelve | per_network
	Credit    string // per_ticket | second_credit | per_day
}

type Ticket struct {
	Text      string  `json:"text"`
	PaidToday float64 `json:"paidToday"`
}

type Reading struct {
	Network string
	Hash    string
	Amount  float64
}

type Lookup struct {
	Status string
	Calls  int
	Note   string
}

type Outcome struct {
	Action   string  `json:"action"`
	Approval bool    `json:"approval"`
	Amount   float64 `json:"amount"`
}

func (o Outcome) String() string {
	switch o.Action {
	case actWait:
		return "Tell the user to wait"
	case actDone:
		return "Tell the user it has arrived"
	case actFailed:
		return "Tell the user it failed and the funds never left"
	case actResend:
		return "Tell the user to send again"
	case actRevoke:
		return "Tell the user to revoke the approval"
	case actNothing:
		return "Tell the user nothing needs doing"
	case actAskHash:
		return "Ask the user for the transaction hash"
	case actCredit:
		if o.Approval {
			return fmt.Sprintf("Ask a lead to approve a credit of %g USD", o.Amount)
		}
		return fmt.Sprintf("Pay a credit of %g USD, no approval", o.Amount)
	}
	return "Hand over to a person"
}

type Run struct {
	Reading Reading
	Runbook string
	Lookup  Lookup
	Outcome Outcome
}

var (
	hashRe   = regexp.MustCompile(`0x[0-9a-f]{8}`)
	amountRe = regexp.MustCompile(`(\d+(?:\.\d+)?) USD\b`)
	wordRe   = regexp.MustCompile(`[a-z]+`)

	networkNames = []struct{ alias, network string }{
		{"bnb smart chain", netBNB}, {"ethereum", netEthereum}, {"tron", netTron}, {"cosmos", netCosmos},
	}
	tokenHome = []struct {
		token   *regexp.Regexp
		network string
	}{
		{regexp.MustCompile(`\bUSDT\b`), netEthereum}, {regexp.MustCompile(`\bETH\b`), netEthereum}, {regexp.MustCompile(`\bBNB\b`), netBNB},
		{regexp.MustCompile(`\bTRX\b`), netTron}, {regexp.MustCompile(`\bATOM\b`), netCosmos},
	}
	finality = map[string]int{netEthereum: 12, netBNB: 15, netTron: 19, netCosmos: 1}
)

func namedNetwork(text string) string {
	low, best, at := strings.ToLower(text), "", len(text)
	for _, n := range networkNames {
		if i := strings.Index(low, n.alias); i >= 0 && i < at {
			best, at = n.network, i
		}
	}
	return best
}

func tokenNetwork(text string) string {
	for _, t := range tokenHome {
		if t.token.MatchString(text) {
			return t.network
		}
	}
	return ""
}

func readTicket(s Settings, t Ticket) Reading {
	r := Reading{Hash: hashRe.FindString(t.Text)}
	if m := amountRe.FindStringSubmatch(t.Text); m != nil {
		r.Amount, _ = strconv.ParseFloat(m[1], 64)
	}
	named, token := namedNetwork(t.Text), tokenNetwork(t.Text)
	switch {
	case s.Network == "usdt_is_bnb" && strings.Contains(t.Text, "USDT"):
		r.Network = netBNB
	case s.Network == "named_first" && named != "":
		r.Network = named
	case token != "":
		r.Network = token
	default:
		r.Network = named
	}
	return r
}

func library(s Settings) []Runbook {
	var out []Runbook
	for _, b := range runbooks {
		if (b.Unwritten && !s.Unstaking) || (b.Retired && s.Search == "skip_retired") {
			continue
		}
		out = append(out, b)
	}
	return out
}

var runbookWords = func() map[string]map[string]bool {
	m := map[string]map[string]bool{}
	for _, b := range runbooks {
		m[b.ID] = words(b.Title + " " + b.Text)
	}
	return m
}()

func words(s string) map[string]bool {
	set := map[string]bool{}
	for _, w := range wordRe.FindAllString(strings.ToLower(s), -1) {
		set[w] = true
	}
	return set
}

// findRunbook returns the runbook sharing the rarest words with the ticket, or "" when none is good enough.
func findRunbook(s Settings, t Ticket) string {
	lib, query := library(s), words(t.Text)
	docs, seen := make([]map[string]bool, len(lib)), map[string]int{}
	newest := 0
	for i, b := range lib {
		docs[i] = runbookWords[b.ID]
		for w := range docs[i] {
			seen[w]++
		}
		if b.Updated > lib[newest].Updated {
			newest = i
		}
	}
	best, top := "", 0.0
	for i, b := range lib {
		score := 0.0
		for w := range docs[i] {
			if query[w] {
				score += math.Log(1 + float64(len(lib))/float64(seen[w]) - 0.9)
			}
		}
		if s.Search == "newest" && i == newest {
			score *= 3
		}
		if score > top+1e-9 {
			best, top = b.ID, score
		}
	}
	if top < s.MatchBar {
		return ""
	}
	return best
}

var errTimeout = errors.New("explorer timed out")

// askExplorer is the simulated block explorer. A slow transaction times out on its first calls.
func askExplorer(network, hash string, call int) (Tx, bool, error) {
	x, ok := transactions[hash]
	if !ok || x.Network != network {
		return Tx{}, false, nil
	}
	if call <= x.Timeouts {
		return Tx{}, false, errTimeout
	}
	return x, !x.Missing, nil
}

func lookUp(s Settings, network, hash string) Lookup {
	if hash == "" {
		return Lookup{Status: stNoHash}
	}
	tries := 1
	if s.Timeout == "retry" {
		tries = 3
	}
	for call := 1; call <= tries; call++ {
		x, found, err := askExplorer(network, hash, call)
		if err != nil {
			continue
		}
		l := Lookup{Calls: call, Status: stNotFound}
		if found {
			l.Status = txStatus(s.Finality, x)
			l.Note = fmt.Sprintf("%d confirmations", x.Confirmations)
			if x.Confirmations == 1 {
				l.Note = "1 confirmation"
			}
		}
		if call > 1 {
			l.Note = strings.TrimPrefix(l.Note+fmt.Sprintf(", answered on call %d", call), ", ")
		}
		return l
	}
	l := Lookup{Calls: tries, Note: "explorer timed out"}
	switch s.Timeout {
	case "retry":
		l.Status = stUnknown
	case "pending":
		l.Status = stPending
	default:
		l.Status = stNotFound
	}
	return l
}

func txStatus(mode string, x Tx) string {
	need := 1
	switch mode {
	case "twelve":
		need = 12
	case "per_network":
		need = finality[x.Network]
	}
	switch {
	case x.Reverted:
		return stFailed
	case x.Confirmations < need:
		return stPending
	}
	return stConfirmed
}

func decide(credit, runbook, status string, amount, paidToday float64) Outcome {
	o := Outcome{Action: actHandOff}
	if status == stUnknown || runbook == "" {
		return o
	}
	switch runbook {
	case topicApproval:
		o.Action = actRevoke
		return o
	case topicOldApprov:
		o.Action = actNothing
		return o
	}
	if status == stNoHash {
		o.Action = actAskHash
		return o
	}
	if runbook == topicCredit {
		if status != stFailed || amount <= 0 {
			return o
		}
		o = Outcome{Action: actCredit, Amount: amount}
		switch credit {
		case "per_day":
			o.Approval = amount+paidToday > dailyLimitUSD
		case "second_credit":
			o.Approval = paidToday > 0
		default:
			o.Approval = amount > dailyLimitUSD
		}
		return o
	}
	switch status {
	case stPending:
		o.Action = actWait
	case stFailed:
		o.Action = actFailed
	case stNotFound:
		o.Action = actResend
	case stConfirmed:
		o.Action = actDone
		if runbook == topicUnstaking {
			o.Action = actWait
		}
	}
	return o
}

func runAgent(s Settings, t Ticket) Run {
	r := Run{Reading: readTicket(s, t), Runbook: findRunbook(s, t)}
	r.Lookup = lookUp(s, r.Reading.Network, r.Reading.Hash)
	r.Outcome = decide(s.Credit, r.Runbook, r.Lookup.Status, r.Reading.Amount, t.PaidToday)
	return r
}
