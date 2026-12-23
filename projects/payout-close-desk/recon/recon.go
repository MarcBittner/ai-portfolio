// Package recon matches the books against a card processor's settlement file and bank deposits.
package recon

import (
	"fmt"
	"sort"
)

const (
	Clearing   = "Processor clearing"
	Receivable = "Installments receivable"
	Fees       = "Processing fees"
	Refunds    = "Sales refunds"
	OwedBack   = "Customer refunds owed"
	DueFrom    = "Due from processor"
	Cash       = "Cash at bank"
	Sales      = "Installment sales"
)

// Fee is the contracted rate, 2.9% + 30c, in cents and rounded half up.
func Fee(gross int64) int64 { return (gross*29+500)/1000 + 30 }

type Installment struct {
	Ref       string
	ChargedOn string
	Amount    int64
	Refunded  bool
}

type Line struct {
	ID          int64
	PayoutID    string
	Ref         string
	Kind        string // charge or refund
	Gross       int64
	Fee         int64
	ProcessedOn string
}

type Payout struct {
	ID     string `json:"id"`
	PaidOn string `json:"paidOn"`
	Net    int64  `json:"reported"`
	Bank   int64  `json:"bank"`
}

type Entry struct {
	Account string `json:"account"`
	Debit   int64  `json:"debit"`
	Credit  int64  `json:"credit"`
}

type Break struct {
	ID     string  `json:"id"`
	Kind   string  `json:"kind"`
	Ref    string  `json:"ref"`
	Payout string  `json:"payout"`
	Why    string  `json:"why"`
	Amount int64   `json:"amount"`
	Entry  []Entry `json:"entry"`
}

type InTransit struct {
	Ref       string `json:"ref"`
	ChargedOn string `json:"chargedOn"`
	Net       int64  `json:"net"`
}

type Result struct {
	Breaks    []Break
	InTransit []InTransit
	Matched   int
}

// ClearingEffect is what posting the entry does to the clearing balance.
func (b Break) ClearingEffect() (n int64) {
	for _, e := range b.Entry {
		if e.Account == Clearing {
			n += e.Debit - e.Credit
		}
	}
	return n
}

func (r Result) InTransitTotal() (n int64) {
	for _, t := range r.InTransit {
		n += t.Net
	}
	return n
}

func dollars(c int64) string {
	sign := ""
	if c < 0 {
		sign, c = "-", -c
	}
	return fmt.Sprintf("%s$%d.%02d", sign, c/100, c%100)
}

type leg struct {
	account string
	amount  int64 // positive debits, negative credits
}

func entry(legs ...leg) []Entry {
	var out []Entry
	for _, l := range legs {
		switch {
		case l.amount > 0:
			out = append(out, Entry{Account: l.account, Debit: l.amount})
		case l.amount < 0:
			out = append(out, Entry{Account: l.account, Credit: -l.amount})
		}
	}
	return out
}

// Match compares the books with the settlement file. A charge on or after cutoff that the
// processor has not paid yet is in transit, not a break.
func Match(books []Installment, lines []Line, payouts []Payout, cutoff string) Result {
	var res Result
	byRef := map[string]Installment{}
	for _, i := range books {
		byRef[i.Ref] = i
	}
	add := func(kind, ref, payout, why string, amount int64, e []Entry) {
		key := ref
		if ref == "" {
			key = payout
		}
		res.Breaks = append(res.Breaks, Break{ID: kind + ":" + key, Kind: kind, Ref: ref, Payout: payout, Why: why, Amount: amount, Entry: e})
	}

	seen := map[string]bool{}
	sorted := append([]Line(nil), lines...)
	sort.Slice(sorted, func(a, b int) bool { return sorted[a].ID < sorted[b].ID })
	for _, l := range sorted {
		inst, booked := byRef[l.Ref]
		if l.Kind == "refund" {
			if booked && inst.Refunded {
				res.Matched++
				continue
			}
			add("refund_not_recorded", l.Ref, l.PayoutID,
				fmt.Sprintf("The processor refunded %s and kept it out of the payout. The books have no refund.", dollars(l.Gross)),
				l.Gross, entry(leg{Refunds, l.Gross}, leg{Clearing, -l.Gross}))
			continue
		}
		switch {
		case !booked:
			add("missing_in_ledger", l.Ref, l.PayoutID,
				fmt.Sprintf("The processor charged %s for an installment the books never recorded.", dollars(l.Gross)),
				l.Gross, entry(leg{Clearing, l.Gross - l.Fee}, leg{Fees, l.Fee}, leg{Receivable, -l.Gross}))
		case seen[l.Ref]:
			add("duplicate_charge", l.Ref, l.PayoutID,
				fmt.Sprintf("The same installment was charged twice. The customer is owed %s back.", dollars(l.Gross)),
				l.Gross, entry(leg{Clearing, l.Gross - l.Fee}, leg{Fees, l.Fee}, leg{OwedBack, -l.Gross}))
		case l.Gross != inst.Amount:
			diff, feeDiff := inst.Amount-l.Gross, l.Fee-Fee(inst.Amount)
			add("amount_mismatch", l.Ref, l.PayoutID,
				fmt.Sprintf("The books say %s. The processor charged %s.", dollars(inst.Amount), dollars(l.Gross)),
				diff, entry(leg{Receivable, diff}, leg{Fees, feeDiff}, leg{Clearing, -(diff + feeDiff)}))
		case l.Fee != Fee(l.Gross):
			diff := l.Fee - Fee(l.Gross)
			add("fee_mismatch", l.Ref, l.PayoutID,
				fmt.Sprintf("The processor took a %s fee. The contract rate gives %s.", dollars(l.Fee), dollars(Fee(l.Gross))),
				diff, entry(leg{Fees, diff}, leg{Clearing, -diff}))
		default:
			res.Matched++
		}
		seen[l.Ref] = true
	}

	for _, i := range books {
		if seen[i.Ref] {
			continue
		}
		net := i.Amount - Fee(i.Amount)
		if i.ChargedOn >= cutoff {
			res.InTransit = append(res.InTransit, InTransit{Ref: i.Ref, ChargedOn: i.ChargedOn, Net: net})
			continue
		}
		add("missing_at_processor", i.Ref, "",
			fmt.Sprintf("Booked as charged on %s, but no payout contains it. The money never arrived.", i.ChargedOn),
			i.Amount, entry(leg{Receivable, i.Amount}, leg{Clearing, -net}, leg{Fees, -Fee(i.Amount)}))
	}

	for _, p := range payouts {
		if short := p.Net - p.Bank; short != 0 {
			add("bank_short", "", p.ID,
				fmt.Sprintf("The processor reported %s but %s reached the bank.", dollars(p.Net), dollars(p.Bank)),
				short, entry(leg{DueFrom, short}, leg{Clearing, -short}))
		}
	}
	return res
}
