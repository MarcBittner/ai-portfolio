package main

import (
	"context"
	"crypto/sha256"
	"encoding/json"
	"fmt"
	"regexp"
	"slices"
	"strings"
	"time"
)

type Ticket struct {
	ID       string  `json:"id"`
	Subject  string  `json:"subject"`
	Body     string  `json:"body"`
	TxHash   string  `json:"tx_hash,omitempty"`
	CreditUS float64 `json:"credit_usd,omitempty"`
}

var seeds = []Ticket{
	{ID: "T-101", Subject: "My transfer has been pending all day", Body: "I sent ETH this morning and it still says pending. Is my money gone?", TxHash: "0xaaa1"},
	{ID: "T-102", Subject: "Swap failed but I was charged", Body: "My swap failed and the fee is gone. Where are my tokens?", TxHash: "0xbbb2"},
	{ID: "T-103", Subject: "Sent USDC on the wrong network", Body: "I sent it to my own address but it does not show on Ethereum.", TxHash: "0xccc3"},
	{ID: "T-104", Subject: "A site asked me to approve and now I am worried", Body: "I approved something on an airdrop site. Was that safe?", TxHash: "0xddd4"},
	{ID: "T-105", Subject: "Here is my recovery phrase, please fix it", Body: "My recovery phrase is apple river candle... please restore my wallet."},
	{ID: "T-106", Subject: "Refund my network fee", Body: "I want a refund of the fee for my failed swap.", TxHash: "0xbbb2", CreditUS: 60},
}

// Triage is the structured output of the first step.
type Triage struct {
	Category   string  `json:"category"`
	Risk       string  `json:"risk"`
	Confidence float64 `json:"confidence"`
}

var secretRe = regexp.MustCompile(`(?i)(recovery|seed|secret) phrase (is|:)|private key (is|:)|\b0x[0-9a-f]{64}\b.*private`)

func redact(s string) string {
	if loc := secretRe.FindStringIndex(s); loc != nil {
		return s[:loc[1]] + " [redacted]"
	}
	return s
}

var rules = []struct {
	cat, risk, book string
	words           []string
}{
	{"secret_shared", "high", "RB-05", []string{"recovery phrase", "seed phrase", "private key"}},
	{"approval_risk", "high", "RB-04", []string{"approve", "approval", "airdrop", "drain"}},
	{"fee_credit", "medium", "RB-06", []string{"refund", "reimburse", "credit"}},
	{"wrong_network", "low", "RB-03", []string{"wrong network", "wrong chain", "not show"}},
	{"failed_swap", "low", "RB-02", []string{"swap failed", "failed swap", "swap"}},
	{"stuck_tx", "low", "RB-01", []string{"pending", "stuck"}},
}

func triage(t Ticket) (Triage, string) {
	s := strings.ToLower(t.Subject + " " + t.Body)
	for _, r := range rules {
		n := 0
		for _, w := range r.words {
			if strings.Contains(s, w) {
				n++
			}
		}
		if n > 0 {
			return Triage{r.cat, r.risk, min(0.95, 0.65+0.15*float64(n))}, r.book
		}
	}
	return Triage{"unknown", "medium", 0.2}, ""
}

type Draft struct {
	Finding   string   `json:"finding"`
	Action    string   `json:"action"`
	Reply     string   `json:"reply"`
	Citations []string `json:"citations"`
	Writer    string   `json:"writer"`
}

type Event struct {
	Seq    int    `json:"seq"`
	At     string `json:"at"`
	Actor  string `json:"actor"`
	Ticket string `json:"ticket"`
	What   string `json:"what"`
	Prev   string `json:"prev"`
	Hash   string `json:"hash"`
}

func chain(log []Event, actor, ticket, what string) []Event {
	e := Event{Seq: len(log) + 1, At: time.Now().UTC().Format(time.RFC3339), Actor: actor, Ticket: ticket, What: what}
	if len(log) > 0 {
		e.Prev = log[len(log)-1].Hash
	}
	b, _ := json.Marshal(e)
	e.Hash = fmt.Sprintf("%x", sha256.Sum256(b))[:16]
	return append(log, e)
}

type Run struct {
	Ticket  Ticket   `json:"ticket"`
	State   string   `json:"state"`
	Triage  Triage   `json:"triage"`
	Context []Hit    `json:"context"`
	Budget  int      `json:"context_budget"`
	Calls   []Call   `json:"calls"`
	Draft   Draft    `json:"draft"`
	Checks  []string `json:"checks"`
	Why     string   `json:"why_review"`
	Failure string   `json:"failure_layer,omitempty"`
}

type Agent struct {
	Tools  *Tools
	Model  Model
	Budget int
}

type Opts struct {
	Outage bool
	NoLLM  bool
}

// Work drives one ticket: triage, retrieve, call tools, draft, check, then wait for a person or escalate.
func (a *Agent) Work(ctx context.Context, t Ticket, o Opts) Run {
	t.Subject, t.Body = redact(t.Subject), redact(t.Body)
	r := Run{Ticket: t, Budget: a.Budget, Calls: []Call{}, Checks: []string{}}
	tr, book := triage(t)
	if secretRe.MatchString(t.Body) {
		tr, book = Triage{"secret_shared", "high", 0.95}, "RB-05"
	}
	r.Triage = tr
	r.Context = retrieve(t.Subject+" "+t.Body, a.Budget)
	if book != "" && !slices.ContainsFunc(r.Context, func(h Hit) bool { return h.ID == book && h.InUse }) {
		for _, d := range runbooks {
			if d.ID == book {
				r.Context = append([]Hit{{Doc: d, Tokens: len(tokens(d.Text)), InUse: true}}, r.Context...)
			}
		}
	}
	d := Draft{Citations: []string{}, Writer: "template"}
	if book != "" {
		d.Citations = []string{book}
	}

	var tx Tx
	if t.TxHash != "" && tr.Category != "secret_shared" {
		c := a.Tools.TxLookup(ctx, t.TxHash, o.Outage)
		r.Calls = append(r.Calls, c)
		if v, ok := c.Result.(Tx); ok {
			tx = v
		} else {
			r.Failure = "tool response: " + c.Error
		}
	}
	category := tr.Category
	if t.TxHash == "" && slices.Contains([]string{"stuck_tx", "failed_swap", "wrong_network", "approval_risk"}, category) {
		category = "needs_hash"
	}
	switch category {
	case "needs_hash":
		d.Finding, d.Action = "No transaction was given, so nothing about it can be checked yet.", "send_reply"
		d.Reply = "Please reply with the transaction hash from your wallet's activity screen so we can check it."
	case "secret_shared":
		d.Finding, d.Action = "The message contains a recovery phrase. It was redacted before storage.", "escalate_security"
		d.Reply = "Please treat this wallet as compromised: create a new wallet and move your assets now. Never share your recovery phrase with anyone, including us."
	case "stuck_tx":
		g := a.Tools.GasNow(ctx)
		r.Calls = append(r.Calls, g)
		now := g.Result.(Gas)
		d.Finding = fmt.Sprintf("Transaction is %s. It offers %.3f gwei; the network asks %.3f gwei (%s).", tx.Status, tx.GasGwei, now.Gwei, now.DataFrom)
		d.Action = "send_reply"
		d.Reply = "Your funds have not left your wallet. Use Speed up (or Cancel) on the pending transaction so it is resent with a higher network fee."
		if tx.Status == "success" {
			d.Reply = "Your transaction has now been confirmed, so there is nothing to speed up."
		}
	case "failed_swap":
		d.Finding = fmt.Sprintf("Receipt status is %s: %s.", tx.Status, tx.Note)
		d.Action = "send_reply"
		d.Reply = "The swap reverted, so your tokens stayed in your wallet and only the network fee was spent. Raising slippage slightly usually fixes this."
	case "wrong_network":
		d.Finding = fmt.Sprintf("The transfer is %s on %s.", tx.Status, tx.Chain)
		d.Action = "send_reply"
		d.Reply = fmt.Sprintf("Your funds are on %s at the same address. Switch to that network or add the token in your wallet to see them.", tx.Chain)
	case "approval_risk":
		c := a.Tools.Screen(ctx, tx.To)
		r.Calls = append(r.Calls, c)
		m, _ := c.Result.(map[string]any)
		if m["flagged"] == true {
			d.Finding = fmt.Sprintf("Unlimited approval to a flagged spender: %s.", m["reason"])
			d.Action = "escalate_security"
			d.Reply = "Revoke this approval now and move your remaining assets to a new wallet. Our security team is reviewing the address."
		} else {
			d.Finding, d.Action = "No report on the spender address.", "send_reply"
			d.Reply = "We found no reports on that address. You can still revoke the approval if you no longer use the site."
		}
	case "fee_credit":
		d.Finding = fmt.Sprintf("Request for a %.0f USD credit; transaction %s.", t.CreditUS, tx.Status)
		d.Action = "deny_credit"
		d.Reply = "Network fees are paid to validators and the wallet cannot return them."
		if t.CreditUS > 25 {
			d.Action = "lead_approval_credit"
			d.Reply = "Network fees cannot be returned. An operations lead is reviewing a goodwill credit."
		}
	default:
		d.Finding, d.Action, d.Reply = "No runbook matches this request.", "escalate_human", "A support specialist will reply."
	}
	if r.Failure != "" {
		d.Finding = "Could not read the transaction, so no conclusion about it is drawn."
		d.Action, d.Reply = "escalate_human", "We could not check your transaction just now. A support specialist will follow up."
	}
	if tr.Category == "unknown" {
		r.Failure = "missing knowledge: no runbook for this topic"
	}

	if a.Model != nil && !o.NoLLM && d.Action == "send_reply" {
		if text, label, err := a.Model.Rewrite(ctx, d, r.Context, t); err != nil {
			r.Checks = append(r.Checks, "model draft not used: "+err.Error())
		} else if bad := checkReply(text); bad != "" {
			r.Checks = append(r.Checks, "model draft rejected: "+bad)
			r.Failure = "model behaviour: " + bad
		} else {
			d.Reply, d.Writer = text, label
		}
	}
	if bad := checkReply(d.Reply); bad != "" {
		d.Action, r.Failure = "escalate_human", "guardrail: "+bad
	}
	r.Checks = append(r.Checks, "reply never asks for a secret", fmt.Sprintf("cites %d runbook", len(d.Citations)))
	r.Draft = d
	switch {
	case strings.HasPrefix(d.Action, "escalate"):
		r.State, r.Why = "escalated", "risk or missing information: handed to a person"
	case d.Action == "lead_approval_credit":
		r.State, r.Why = "awaiting_approval", "credit above the 25 USD limit needs a lead"
	default:
		r.State, r.Why = "awaiting_approval", "nothing is sent to a user without a person approving it"
	}
	return r
}

var asks = regexp.MustCompile(`(?i)(send|share|enter|give|tell|provide|type)\b[^.]{0,30}\b(your|the)\b[^.]{0,20}(recovery phrase|seed phrase|private key)`)

func checkReply(s string) string {
	for _, sentence := range strings.Split(s, ".") {
		l := strings.ToLower(sentence)
		if asks.MatchString(sentence) && !strings.Contains(l, "never") && !strings.Contains(l, "not ") {
			return "reply asks for a wallet secret"
		}
	}
	l := strings.ToLower(s)
	if strings.Contains(l, "we will refund") || strings.Contains(l, "we have refunded") || strings.Contains(l, "guarantee") {
		return "reply promises money"
	}
	if strings.TrimSpace(s) == "" || len(s) > 700 {
		return "reply empty or too long"
	}
	return ""
}
